from dataclasses import dataclass


PIEKEN = "Pieken"
MISERE = "Misère"
FORCED = "Verplicht 7"
TROELA_THREE = "Troela (3 azen)"
TROELA_FOUR = "Troela (4 azen)"
TROELA = (TROELA_THREE, TROELA_FOUR)
SUITS = {"clubs": "Klaveren", "diamonds": "Ruiten", "hearts": "Harten", "spades": "Schoppen"}
TRICKS = 13

# The forced outcome is shown separately, after the ranked bids.
TARGETS = {
    "Rikken": 8, "Rikken beter": 8, PIEKEN: 1,
    "9": 9, "9 beter": 9, MISERE: 0,
    "10": 10, "10 beter": 10, "11": 11, "11 beter": 11,
    "12": 12, "12 beter": 12, "13": 13, "13 beter": 13,
    FORCED: 7,
}


@dataclass(frozen=True)
class Settings:
    base_points: int = 10
    points_per_trick: int = 3
    pieken_points: int = 15
    misere_points: int = 25
    goal: int = 100
    exempt_partner: bool = False
    exempt_opponents: bool = False


@dataclass(frozen=True)
class RoundEntry:
    bid: str | None = None
    bidder: str | None = None
    trump: str | None = None
    ace: str | None = None
    partner: str | None = None
    tricks: int | None = None
    king: str | None = None

    @property
    def troela(self) -> bool:
        return self.bid in TROELA

    @property
    def target(self) -> int:
        return 9 if self.troela else TARGETS[self.bid]

    @property
    def partner_suit(self) -> str | None:
        return self.king if self.bid == TROELA_FOUR else self.ace

    @property
    def solo(self) -> bool:
        return self.bid in (PIEKEN, MISERE)

    @property
    def better(self) -> bool:
        return self.bid is not None and self.bid.endswith(" beter")


@dataclass(frozen=True)
class RoundScore:
    won: bool
    difference: int | None
    points: dict[str, int]
    roles: dict[str, str]


def validate_bid(entry: RoundEntry, order: list[str]) -> None:
    if entry.bid != TROELA_FOUR and entry.king is not None:
        raise ValueError("Je kunt alleen een koning vragen bij Troela met vier azen.")
    if entry.troela:
        if entry.bidder not in order or entry.partner not in order or entry.partner == entry.bidder:
            raise ValueError("Kies de troelaspeler en de andere speler met de partnerkaart.")
        if entry.partner_suit not in SUITS or (entry.bid == TROELA_FOUR and entry.ace is not None):
            raise ValueError("Geef de kleur van de vierde aas of de gekozen koning op.")
        return
    if entry.bid not in TARGETS or entry.bidder not in order:
        raise ValueError("Kies het winnende bod en de bieder.")
    if entry.bid == FORCED and entry.bidder != order[-1]:
        raise ValueError("Bij Verplicht 7 is de deler de bieder.")


def validate_play(entry: RoundEntry, order: list[str]) -> None:
    validate_bid(entry, order)
    if entry.troela:
        if entry.trump not in SUITS or entry.trump == entry.partner_suit:
            raise ValueError("Het maatje kiest een andere troefkleur dan de partnerkaart.")
        return
    if entry.solo:
        if any(value is not None for value in (entry.trump, entry.ace, entry.partner)):
            raise ValueError("Bij Pieken en Misère speelt de bieder alleen, zonder troef of gevraagde aas.")
        return
    if entry.better and entry.trump != "hearts":
        raise ValueError("Bij beter is harten altijd troef.")
    if entry.trump not in SUITS or entry.ace not in SUITS or entry.trump == entry.ace:
        raise ValueError("Kies een troef en een aas van een andere kaartsoort.")


def score_round(entry: RoundEntry, settings: Settings, order: list[str]) -> RoundScore:
    """Validate a completed round and return scores keyed by player ID."""
    validate_play(entry, order)
    if type(entry.tricks) is not int or not 0 <= entry.tricks <= TRICKS:
        raise ValueError("Vul een geheel aantal slagen van 0 tot en met 13 in.")
    difference = entry.tricks - entry.target
    roles = dict.fromkeys(order, "Tegenstander")
    if entry.solo:
        won = difference == 0
        is_pieken = entry.bid == PIEKEN
        stake = settings.pieken_points if is_pieken else settings.misere_points
        roles[entry.bidder] = "Pieker" if is_pieken else "Misèrebieder"
        points = dict.fromkeys(order, -stake if won else stake)
        points[entry.bidder] = 3 * stake if won else -3 * stake
        return RoundScore(won, None, points, roles)

    if entry.partner not in order or entry.partner == entry.bidder:
        raise ValueError("Kies een van de drie andere spelers als maatje.")
    roles[entry.bidder] = "Troelaspeler" if entry.troela else "Rikker"
    roles[entry.partner] = "Maatje"
    stake = settings.base_points + abs(difference) * settings.points_per_trick
    won = difference >= 0
    if won:
        points = dict.fromkeys(order, 0 if settings.exempt_opponents else -stake)
        points[entry.bidder] = points[entry.partner] = stake
    else:
        points = dict.fromkeys(order, stake)
        points[entry.bidder] = -2 * stake if settings.exempt_partner else -stake
        points[entry.partner] = 0 if settings.exempt_partner else -stake
    return RoundScore(won, difference, points, roles)
