class ConnectorError(Exception):
    def __init__(self, message: str, retryable: bool = True):
        super().__init__(message)
        self.retryable = retryable


class BaseConnector:
    name = "base"

    def __init__(
        self,
        name: str,
        data: dict | None = None,
        transient_failures: int = 0,
        down: bool = False,
    ):
        self.name = name
        self.data: dict = data if data is not None else {}
        self.transient_failures = transient_failures
        self.down = down
        self._calls = 0

    def get(self, person_id: str) -> dict | None:
        return self.data.get(person_id)

    def set(self, person_id: str, changes: dict) -> dict:
        self._calls += 1

        if self.down:
            raise ConnectorError(f"{self.name} is down", retryable=True)

        if self._calls <= self.transient_failures:
            raise ConnectorError(
                f"{self.name} transient failure ({self._calls}/{self.transient_failures})",
                retryable=True,
            )

        record = self.data.setdefault(person_id, {})
        record.update(changes)
        return {"system": self.name, "status": "applied", "changes": dict(changes)}


class Workday(BaseConnector):
    pass


class Okta(BaseConnector):
    pass


class ExpoIT(BaseConnector):
    pass


class CohortTracker(BaseConnector):
    pass


def build_default_connectors() -> dict[str, BaseConnector]:
    person = {
        "P-0001": {
            "HireDate": "2026-09-08",
            "LegalName": "Amanpreet Kaur",
            "PreferredName": "Aman",
            "Location": "London",
        }
    }
    return {
        "workday": Workday("workday", data=person),
        "okta": Okta(
            "okta",
            data={
                "P-0001": {
                    "startDate": "2026-09-08",
                    "displayName": "Amanpreet Kaur",
                    "firstName": "Aman",
                }
            },
        ),
        "expoit": ExpoIT(
            "expoit",
            data={
                "P-0001": {
                    "ship_by": "2026-09-03",
                    "recipient_name": "Amanpreet Kaur",
                    "ship_to": "London",
                }
            },
        ),
        "tracker": CohortTracker(
            "tracker",
            data={
                "P-0001": {
                    "cohort_week": "2026-09-08",
                    "name": "Amanpreet Kaur",
                }
            },
        ),
    }
