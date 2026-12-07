"""
Smart Xerox Center - Standalone Local Print Agent
Runs on the shop counter PC to bridge web orders with local USB/Windows spooler printers.
"""

import sys
import os
import time
import argparse
import requests
import json
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger("SmartXeroxAgent")


class SmartXeroxPrintAgent:
    def __init__(self, server_url, api_token, poll_interval=5):
        self.server_url = server_url.rstrip('/')
        self.api_token = api_token
        self.poll_interval = poll_interval
        self.headers = {
            'X-Print-Agent-Token': self.api_token,
            'User-Agent': 'SmartXeroxPrintAgent/1.0'
        }

    def send_heartbeat(self):
        try:
            url = f"{self.server_url}/api/agent/heartbeat/"
            res = requests.post(url, headers=self.headers, timeout=5)
            if res.status_code == 200:
                logger.info("Heartbeat synced with Smart Xerox Center server.")
                return True
        except Exception as e:
            logger.warning(f"Heartbeat failed: {e}")
        return False

    def poll_next_job(self):
        try:
            url = f"{self.server_url}/api/agent/poll-job/"
            res = requests.get(url, headers=self.headers, timeout=8)
            if res.status_code == 200:
                data = res.json()
                if data.get('has_job'):
                    return data['job']
            elif res.status_code == 403:
                logger.error("Authentication failed: Invalid API Token.")
        except Exception as e:
            logger.warning(f"Job polling error: {e}")
        return None

    def download_file(self, download_url, destination_path):
        try:
            res = requests.get(download_url, headers=self.headers, stream=True, timeout=30)
            if res.status_code == 200:
                os.makedirs(os.path.dirname(destination_path), exist_ok=True)
                with open(destination_path, 'wb') as f:
                    for chunk in res.iter_content(chunk_size=8192):
                        f.write(chunk)
                return True
        except Exception as e:
            logger.error(f"Download failed for {download_url}: {e}")
        return False

    def print_to_windows_spooler(self, file_path, printer_name):
        logger.info(f"Submitting '{file_path}' to local printer: {printer_name}")
        if os.name == 'nt':
            try:
                import win32api
                import win32print
                # Verify printer exists
                printers = [p[2] for p in win32print.EnumPrinters(win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS)]
                target_printer = printer_name if printer_name in printers else win32print.GetDefaultPrinter()

                # Print via ShellExecute
                win32api.ShellExecute(0, "print", file_path, f'/d:"{target_printer}"', ".", 0)
                logger.info(f"Document dispatched to Windows spooler ({target_printer}).")
                return True, f"Printed via {target_printer}"
            except Exception as e:
                logger.error(f"Windows Spooler printing failed: {e}")
                return False, str(e)
        else:
            # Simulation on non-Windows
            logger.info(f"[SIMULATION] Mock printing {file_path} on {printer_name}")
            time.sleep(2)
            return True, "Simulated print success"

    def update_job_status(self, job_id, status, error_message=''):
        try:
            url = f"{self.server_url}/api/agent/update-job/"
            payload = {
                'job_id': job_id,
                'status': status,
                'error_message': error_message
            }
            res = requests.post(url, headers=self.headers, json=payload, timeout=8)
            return res.status_code == 200
        except Exception as e:
            logger.error(f"Failed to update job status: {e}")
            return False

    def run(self):
        logger.info("=" * 60)
        logger.info("Smart Xerox Center - Local Print Agent Started")
        logger.info(f"Target Server : {self.server_url}")
        logger.info(f"Poll Interval : {self.poll_interval}s")
        logger.info("=" * 60)

        self.send_heartbeat()

        while True:
            try:
                job = self.poll_next_job()
                if job:
                    job_id = job['job_id']
                    order_id = job['order_id']
                    download_url = job['download_url']
                    filename = job['filename']
                    printer_name = job.get('printer_name', 'HP LaserJet Pro')

                    logger.info(f"Found Approved Job #{job_id} for Order {order_id} ({filename})")
                    self.update_job_status(job_id, 'PRINTING')

                    # Download document
                    temp_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'agent_cache')
                    local_path = os.path.join(temp_dir, f"{order_id}_{filename}")

                    if self.download_file(download_url, local_path):
                        success, msg = self.print_to_windows_spooler(local_path, printer_name)
                        if success:
                            self.update_job_status(job_id, 'COMPLETED')
                            logger.info(f"Job #{job_id} successfully printed and marked READY.")
                        else:
                            self.update_job_status(job_id, 'FAILED', msg)
                            logger.error(f"Job #{job_id} failed: {msg}")
                    else:
                        self.update_job_status(job_id, 'FAILED', "Failed to download file from server")

                time.sleep(self.poll_interval)
            except KeyboardInterrupt:
                logger.info("Print Agent stopped by user.")
                break
            except Exception as e:
                logger.error(f"Unexpected agent error: {e}")
                time.sleep(self.poll_interval)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Smart Xerox Center Local Print Agent")
    parser.add_argument('--server', default='http://127.0.0.1:8000', help='Server URL')
    parser.add_argument('--token', default='sxc_agent_secret_token_rahul_patel_2026', help='Agent API Token')
    parser.add_argument('--interval', type=int, default=5, help='Polling interval in seconds')
    args = parser.parse_args()

    agent = SmartXeroxPrintAgent(args.server, args.token, args.interval)
    agent.run()
