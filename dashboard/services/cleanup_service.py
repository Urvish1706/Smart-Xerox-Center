import os
import logging
from datetime import timedelta
from decimal import Decimal
from django.utils import timezone
from django.db.models import Q
from dashboard.models import ShopSettings
from printing.models import PrintOrder, PrintOrderFile, OrderStatus

logger = logging.getLogger(__name__)


class FileCleanupService:
    """
    Automated and manual privacy cleanup service for customer documents.
    Purges uploaded customer files and thumbnails after a configurable retention period
    (default 2 days / 48 hours) once orders are marked DELIVERED or CANCELLED.
    Metadata and order history remain preserved for accounting and reporting.
    """

    @classmethod
    def get_cleanup_stats(cls):
        """
        Returns stats about document storage and purge status.
        """
        shop_settings = ShopSettings.get_settings()
        retention_days = shop_settings.file_retention_days
        cutoff = timezone.now() - timedelta(days=retention_days)

        total_files = PrintOrderFile.objects.count()
        purged_files = PrintOrderFile.objects.filter(is_purged=True).count()

        eligible_orders = PrintOrder.objects.filter(
            status__in=[OrderStatus.DELIVERED, OrderStatus.CANCELLED]
        ).filter(
            Q(delivered_at__lte=cutoff) | (Q(delivered_at__isnull=True) & Q(updated_at__lte=cutoff))
        )

        pending_purge = PrintOrderFile.objects.filter(
            order__in=eligible_orders,
            is_purged=False
        ).count()

        active_files = total_files - purged_files

        return {
            'retention_days': retention_days,
            'enable_auto_cleanup': shop_settings.enable_auto_cleanup,
            'total_files': total_files,
            'purged_files': purged_files,
            'active_files': active_files,
            'pending_purge': pending_purge,
            'cutoff_date': cutoff,
        }

    @classmethod
    def cleanup_expired_files(cls, days=None, force=False):
        """
        Purges physical files of delivered/cancelled orders older than retention_days.
        """
        shop_settings = ShopSettings.get_settings()
        if not force and not shop_settings.enable_auto_cleanup:
            return {
                'success': False,
                'message': 'Auto-cleanup is disabled in Shop Settings.',
                'purged_files_count': 0,
                'orders_affected': 0,
                'freed_bytes': 0,
            }

        retention_days = days if days is not None else shop_settings.file_retention_days
        cutoff = timezone.now() - timedelta(days=retention_days)

        eligible_orders = PrintOrder.objects.filter(
            status__in=[OrderStatus.DELIVERED, OrderStatus.CANCELLED]
        ).filter(
            Q(delivered_at__lte=cutoff) | (Q(delivered_at__isnull=True) & Q(updated_at__lte=cutoff))
        )

        files_to_purge = PrintOrderFile.objects.filter(
            order__in=eligible_orders,
            is_purged=False
        ).select_related('order')

        purged_count = 0
        freed_bytes = 0
        affected_order_ids = set()

        for file_obj in files_to_purge:
            try:
                # 1. Delete physical document file
                if file_obj.file and hasattr(file_obj.file, 'path'):
                    try:
                        file_path = file_obj.file.path
                        if os.path.exists(file_path):
                            file_size = os.path.getsize(file_path)
                            freed_bytes += file_size
                            os.remove(file_path)
                    except Exception as e:
                        logger.warning(f"Error removing physical file {file_obj.file}: {e}")

                # 2. Delete preview thumbnail
                if file_obj.page_thumbnail and hasattr(file_obj.page_thumbnail, 'path'):
                    try:
                        thumb_path = file_obj.page_thumbnail.path
                        if os.path.exists(thumb_path):
                            os.remove(thumb_path)
                    except Exception as e:
                        logger.warning(f"Error removing thumbnail {file_obj.page_thumbnail}: {e}")

                # 3. Mark file as purged
                file_obj.is_purged = True
                file_obj.purged_at = timezone.now()
                file_obj.save(update_fields=['is_purged', 'purged_at'])

                purged_count += 1
                affected_order_ids.add(file_obj.order_id)
            except Exception as e:
                logger.error(f"Failed to purge PrintOrderFile ID {file_obj.id}: {e}")

        freed_mb = freed_bytes / (1024 * 1024)

        return {
            'success': True,
            'message': f"Cleaned up {purged_count} files across {len(affected_order_ids)} orders. Freed {freed_mb:.2f} MB storage.",
            'purged_files_count': purged_count,
            'orders_affected': len(affected_order_ids),
            'freed_bytes': freed_bytes,
            'freed_mb': round(freed_mb, 2),
        }
