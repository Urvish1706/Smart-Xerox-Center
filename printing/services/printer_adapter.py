import os
import time
import logging
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class BasePrinterAdapter(ABC):
    def __init__(self, printer_model):
        self.printer = printer_model

    @abstractmethod
    def send_to_printer(self, file_path, job_title="Smart Xerox Job", options=None):
        """
        Sends file to printer. Returns dict with success (bool), job_id (str), and message (str).
        """
        pass

    @abstractmethod
    def check_printer_status(self):
        """
        Queries printer status (ONLINE, PRINTING, OFFLINE, ERROR).
        """
        pass


class WindowsSpoolerAdapter(BasePrinterAdapter):
    """
    Adapter communicating with Windows Print Spooler via win32print.
    """
    def send_to_printer(self, file_path, job_title="Smart Xerox Job", options=None):
        if not os.path.exists(file_path):
            return {'success': False, 'job_id': '', 'message': f"File not found: {file_path}"}

        printer_name = self.printer.spooler_name or self.printer.name
        try:
            import win32print
            import win32api

            # Try to print document directly using ShellExecute 'print' action
            try:
                win32api.ShellExecute(0, "print", file_path, f'/d:"{printer_name}"', ".", 0)
                return {
                    'success': True,
                    'job_id': f"WIN-{int(time.time())}",
                    'message': f"Successfully queued to Windows spooler '{printer_name}'"
                }
            except Exception as shell_err:
                # Direct raw spooler fallback
                hPrinter = win32print.OpenPrinter(printer_name)
                try:
                    hJob = win32print.StartDocPrinter(hPrinter, 1, (job_title, None, "RAW"))
                    win32print.StartPagePrinter(hPrinter)
                    with open(file_path, "rb") as f:
                        win32print.WritePrinter(hPrinter, f.read())
                    win32print.EndPagePrinter(hPrinter)
                    win32print.EndDocPrinter(hPrinter)
                    return {
                        'success': True,
                        'job_id': f"RAW-{hJob}",
                        'message': f"Raw print sent to spooler {printer_name} (Job #{hJob})"
                    }
                finally:
                    win32print.ClosePrinter(hPrinter)

        except Exception as e:
            logger.error(f"Windows Spooler Error: {e}")
            return {
                'success': False,
                'job_id': '',
                'message': f"Spooler error on '{printer_name}': {str(e)}"
            }

    def check_printer_status(self):
        printer_name = self.printer.spooler_name or self.printer.name
        try:
            import win32print
            hPrinter = win32print.OpenPrinter(printer_name)
            info = win32print.GetPrinter(hPrinter, 2)
            win32print.ClosePrinter(hPrinter)
            status_flags = info.get('Status', 0)
            if status_flags == 0:
                return 'ONLINE'
            elif status_flags & win32print.PRINTER_STATUS_BUSY:
                return 'PRINTING'
            elif status_flags & (win32print.PRINTER_STATUS_OFFLINE | win32print.PRINTER_STATUS_NOT_AVAILABLE):
                return 'OFFLINE'
            else:
                return 'ERROR'
        except Exception:
            return 'OFFLINE'


class CupsAdapter(BasePrinterAdapter):
    """
    Adapter for Linux / macOS CUPS printing system.
    """
    def send_to_printer(self, file_path, job_title="Smart Xerox Job", options=None):
        import subprocess
        printer_name = self.printer.name
        cmd = ['lp', '-d', printer_name, '-t', job_title, file_path]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, check=True)
            return {
                'success': True,
                'job_id': res.stdout.strip(),
                'message': f"Sent to CUPS queue '{printer_name}'"
            }
        except Exception as e:
            return {
                'success': False,
                'job_id': '',
                'message': f"CUPS execution error: {str(e)}"
            }

    def check_printer_status(self):
        import subprocess
        try:
            res = subprocess.run(['lpstat', '-p', self.printer.name], capture_output=True, text=True)
            if 'idle' in res.stdout.lower():
                return 'ONLINE'
            elif 'printing' in res.stdout.lower():
                return 'PRINTING'
            else:
                return 'OFFLINE'
        except Exception:
            return 'OFFLINE'


class MockPrinterAdapter(BasePrinterAdapter):
    """
    Mock adapter for testing, development, and fallback simulation.
    """
    def send_to_printer(self, file_path, job_title="Smart Xerox Job", options=None):
        if not os.path.exists(file_path):
            return {'success': False, 'job_id': '', 'message': f"File not found: {file_path}"}
        fake_job_id = f"MOCK-{int(time.time())}"
        return {
            'success': True,
            'job_id': fake_job_id,
            'message': f"[DEMO MODE] Job dispatched to virtual printer '{self.printer.name}'"
        }

    def check_printer_status(self):
        return 'ONLINE'


def get_printer_adapter(printer):
    """
    Factory function resolving printer adapter based on connection_type and operating system.
    """
    conn = printer.connection_type
    if conn == 'SPOOLER':
        # Check if running on Windows with win32print available
        if os.name == 'nt':
            try:
                import win32print
                return WindowsSpoolerAdapter(printer)
            except ImportError:
                return MockPrinterAdapter(printer)
        else:
            return MockPrinterAdapter(printer)
    elif conn == 'CUPS':
        if os.name != 'nt':
            return CupsAdapter(printer)
        return MockPrinterAdapter(printer)
    elif conn == 'MOCK':
        return MockPrinterAdapter(printer)
    else:
        # Default fallback
        if os.name == 'nt':
            return WindowsSpoolerAdapter(printer)
        return MockPrinterAdapter(printer)
