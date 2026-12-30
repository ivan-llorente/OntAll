"""Stands in for the systems of the company: payments, bank, cards, accounts, shops, mail, customers, parcels and the ledger. One function for each operation. None of them knows from which flow it is called.
A real one would have the same call: an operation, what it is told and a key, so that the same request is never done twice."""
import re

PARCELS = {"October": 1180.40, "November": 1180.40}      # what the parcels of each month should cost
SHOPS = {"NBL*DIGITAL 0442": "Nebula Digital, games for the telephone", "PELIPLUS MENSUAL": "Peliplus, films every month", "VTX*GADGETS 8841": "Vortex Gadgets, an online shop of electronics", "CAJERO 0317": "A cash machine in Calle Mayor"}      # who is behind the name that a charge has
SPAIN = "ES91"                                           # in the simulation, only accounts that begin like this are of whoever asks


def _nothing(told):
    return {}


OPERATIONS = {
    "identity.send": _nothing, "app.ask": _nothing, "app.send": _nothing, "alerts.open": _nothing, "customers.phone": _nothing,
    "none": _nothing, "mail.send": _nothing, "mail.ask": _nothing, "mail.team": _nothing, "payments.pay": _nothing, "crm.update": _nothing, "ledger.record": _nothing, "cards.block": _nothing, "payments.take": _nothing,
    "accounts.block": _nothing, "accounts.unblock": _nothing, "accounts.receive": _nothing, "accounts.move": _nothing, "accounts.close": _nothing, "accounts.only_holds": _nothing,
    "bank.holder": lambda told: {"holder": "matches" if re.sub(r"\s", "", told["account"]).startswith(SPAIN) else "somebody else"},
    "shops.name": lambda told: {"name": SHOPS.get(told["shop"], told["shop"])},
    "shipments.total": lambda told: {"total": PARCELS.get(told["month"], 0.0)},
}
LEAVES = {"alerts.open": lambda told: {"fraud_alert": True}, "customers.phone": lambda told: {"phone": told["telephone"]}}      # what stays changed in the customer. The assistant reads it too
DELICATE = {"payments.pay", "payments.take", "crm.update", "cards.block", "customers.phone", "accounts.block", "accounts.unblock", "accounts.move", "accounts.close"}      # money, the card, the account and the data of a customer: they should wait for something else
READS = {"none", "bank.holder", "shipments.total", "shops.name"}      # these change nothing outside


class Systems:
    KNOWN = {*OPERATIONS, "model.read"}      # the model is not a system, but a card asks for it in the same way

    def __init__(self, store, services=None):
        """`services`: {operation: (what its API says that it answers, whether it only reads)}, of the services that publish their artifacts."""
        self.store, self.services = store, services or {}

    def do(self, operation, key, case, told):
        """Returns what the system answers. What changes something outside is written down once for each key."""
        if operation in self.services:
            api, reads = self.services[operation]
            if not reads:
                self.store.effect(key, case, operation, told)
            return {**api["answers"], **next((other for takes, by in api["instead"].items() for value, other in by.items() if told.get(takes) == value), {})}
        if operation not in OPERATIONS:      # the service no longer has it
            raise LookupError(operation)
        if operation not in READS:
            self.store.effect(key, case, operation, told)
        if operation in LEAVES:
            self.store.change_customer(case, LEAVES[operation](told))
        return OPERATIONS[operation](told)
