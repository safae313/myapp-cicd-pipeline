import logging
import time
from celery_app import celery

logger = logging.getLogger(__name__)


@celery.task(
    name="tasks.send_order_email",
    bind=True,
    max_retries=3,
    default_retry_delay=10
)
def send_order_email(self, order_id, customer_name, customer_email):
    try:
        logger.info("Preparing email for order %s", order_id)

        # Simulation d'un envoi d'e-mail
        time.sleep(2)

        logger.info(
            "Email successfully sent to %s for order %s",
            customer_email,
            order_id
        )

        return {
            "status": "sent",
            "order_id": order_id,
            "customer_email": customer_email
        }

    except Exception as exc:
        logger.exception("Email sending failed for order %s", order_id)
        raise self.retry(exc=exc)