"""Notification service for Telegram and Discord alerts."""

from __future__ import annotations

import httpx

from src.shared.logger import logger


class NotificationService:
    """Sends alerts via Telegram or Discord."""

    def __init__(
        self,
        provider: str = "telegram",
        bot_token: str = "",
        chat_id: str = "",
        webhook_url: str = "",
    ) -> None:
        self.provider = provider
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.webhook_url = webhook_url or chat_id

    def send(self, message: str) -> bool:
        """Send a notification.

        Args:
            message: The notification message.

        Returns:
            True if sent successfully.
        """
        if self.provider == "telegram":
            return self._send_telegram(message)
        elif self.provider == "discord":
            return self._send_discord(message)
        return False

    def _send_telegram(self, message: str) -> bool:
        """Send via Telegram Bot API.

        Args:
            message: Text to send.

        Returns:
            True if sent.
        """
        if not self.bot_token or not self.chat_id:
            logger.warning("Telegram configured but no bot_token or chat_id set")
            return False

        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        try:
            response = httpx.post(
                url,
                json={"chat_id": self.chat_id, "text": message, "parse_mode": "HTML"},
                timeout=10.0,
            )
            response.raise_for_status()
            logger.info("Telegram notification sent")
            return True
        except Exception as exc:
            logger.error(f"Telegram notification failed: {exc}")
            return False

    def _send_discord(self, message: str) -> bool:
        """Send via Discord Webhook.

        Args:
            message: Text to send.

        Returns:
            True if sent.
        """
        if not self.webhook_url:
            logger.warning("Discord configured but no webhook URL set")
            return False

        try:
            response = httpx.post(
                self.webhook_url,
                json={"content": message},
                timeout=10.0,
            )
            response.raise_for_status()
            logger.info("Discord notification sent")
        except Exception as exc:
            logger.error(f"Discord notification failed: {exc}")
            return False
        return True


def build_notifier(config) -> NotificationService:
    """Build a NotificationService from AppConfig.

    Args:
        config: AppConfig instance with notification settings.

    Returns:
        Configured NotificationService.
    """
    api_keys = config.api_keys
    return NotificationService(
        provider=config.notification.provider,
        bot_token=api_keys.get("TELEGRAM_BOT_TOKEN", config.notification.telegram_bot_token),
        chat_id=api_keys.get("TELEGRAM_CHAT_ID", config.notification.telegram_chat_id),
    )
