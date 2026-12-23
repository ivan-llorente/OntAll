"""Takes out of what people write the numbers that must not be kept: those of a card and the codes. It is done before anything is saved or sent to the model.
It is a net, not a guarantee: a number written in words, or in two messages, goes through."""
import re

HIDDEN = "••••"
RUN = re.compile(r"(?<![\w])(?P<iban>[A-Za-z]{2})?\d+(?:[ \u00a0\u202f.\-–/]{1,3}\d+)*")       # digits in groups, as they are usually written
CODE_WORDS = (r"c[óo]digos?|codes?|c[óo]di[sg]?|codici|codice|kode\w*|passcodes?|pin|pina|cvv2?|cvc2?|cv2|tan|otp|"
              r"passwords?|passwor\w*|mots? de passe|contrase[ñn]as?|contrasenyes?|contrasenya|contrasinal|contrasinais|pasahitz\w*|palavras?-passe|senhas?|clave|claves")
NOT_CODES = r"post\w*|zip|error|fehler\w*|erreur|errore|erro|errorea|iban|bic|swift|promo\w*|descuento|discount"
CODE = re.compile(rf"(?<!error )\b(?:{CODE_WORDS})\b(?!\s+(?:de\s+|d')?(?:{NOT_CODES})\b)(?P<between>\D{{0,40}}?)(?P<code>(?<![\w.,])\d(?:[ \-]?\d){{2,7}})(?![\w]|[.,]\d|\s*[€$£%])", re.IGNORECASE)


def luhn(digits):
    """The sum that the number of a real card passes."""
    return sum(sum(divmod(int(d) * (1 + n % 2), 10)) for n, d in enumerate(reversed(digits))) % 10 == 0


def _is_card(digits):
    mistyped = len(digits) in (15, 16) and digits[0] in "23456"      # as long as a card and beginning like one: somebody may have got a digit wrong
    return 13 <= len(digits) <= 19 and (mistyped or luhn(digits))


def _cards(run):
    """The same digits without the cards among them. The date and the code of the card may come after it."""
    if run["iban"]:
        return run[0]
    text, groups, begin, kept = run[0], list(re.finditer(r"\d+", run[0])), 0, ""
    n = 0
    while n < len(groups):
        end = next((m for m in range(min(len(groups), n + 19), n, -1) if _is_card("".join(g[0] for g in groups[n:m]))), None)
        if end:
            kept += text[begin:groups[n].start()] + HIDDEN
            begin = groups[end - 1].end()
        n = end or n + 1
    return kept + text[begin:]


def hide(text):
    text = RUN.sub(_cards, text)
    return CODE.sub(lambda m: m[0][:m.start("code") - m.start()] + HIDDEN, text)
