class DomainError(Exception):
    """Базовое доменное исключение."""


class ClientNotFound(DomainError):
    def __init__(self, tg_id: int) -> None:
        self.tg_id = tg_id
        super().__init__(f"Client with tg_id={tg_id} not found")


class SubscriptionNotFound(DomainError):
    def __init__(self, sub_id: str) -> None:
        self.sub_id = sub_id
        super().__init__(f"Subscription {sub_id} not found")


class VpnPanelError(DomainError):
    """Ошибка при обращении к VPN-панели."""