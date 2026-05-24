"""
Scheduler - Tâches planifiées automatiques
Rappels de loyer quotidiens à 9h00 (Europe/Paris)
"""

import logging
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler(timezone="Europe/Paris")


def start_scheduler():
    """Démarre le scheduler et enregistre les tâches"""
    from app.tasks.reminder_tasks import check_payment_reminders, send_monthly_summary

    # Rappels quotidiens à 9h00
    scheduler.add_job(
        check_payment_reminders,
        CronTrigger(hour=9, minute=0),
        id="daily_payment_reminders",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    # Bilan mensuel le 1er de chaque mois à 8h00
    scheduler.add_job(
        send_monthly_summary,
        CronTrigger(day=1, hour=8, minute=0),
        id="monthly_summary",
        replace_existing=True,
        misfire_grace_time=3600,
    )

    scheduler.start()
    logger.info(
        "✅ Scheduler démarré — rappels quotidiens à 9h00, bilan mensuel le 1er à 8h00 (Europe/Paris)"
    )


def stop_scheduler():
    """Arrête proprement le scheduler"""
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler arrêté")
