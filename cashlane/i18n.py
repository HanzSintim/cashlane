"""French versions of every message the lane or a device driver can show
a customer. Each message is sent in both languages; the kiosk picks.

Exact sentences first, then patterns for the ones with values in them.
A message with no translation falls back to English (tests check that
every message the code can produce has one).
"""

import re

EXACT = {
    "This voucher is not valid or was already used.": "Ce bon n'est pas valable ou a déjà été utilisé.",
    "The machine is not taking cash right now.": "La caisse n'accepte pas d'espèces pour le moment.",
    "Not recognised. Please take it back.": "Non reconnu. Merci de le reprendre.",
    "This machine does not take this note.": "Cette caisse n'accepte pas ce billet.",
    "Not enough change in the machine for this one.": "Pas assez de monnaie dans la caisse pour celui-ci.",
    "Coin not recognised. Please take it back.": "Pièce non reconnue. Merci de la reprendre.",
    "Note returned: not recognised, or not taken right now.": "Billet rendu : non reconnu, ou non accepté pour le moment.",
    "Note returned.": "Billet rendu.",
    "The note slot is shut or busy. Wait a moment.": "Le lecteur de billets est fermé ou occupé. Patientez un instant.",
    "Sorry for the wait. Your payment is still here: carry on.": "Désolé pour l'attente. Votre paiement est conservé : vous pouvez continuer.",
    "Scan an item first": "Scannez d'abord un article",
    "Nothing left to pay": "Plus rien à payer",
    "Nothing to pay": "Rien à payer",
    "Nothing to pay by card": "Rien à payer par carte",
    "Something is still left to pay": "Il reste encore un montant à payer",
    "Cash already inserted. Pay the rest or cancel for a refund.": "Des espèces ont déjà été insérées. Payez le reste ou annulez pour être remboursé.",
}

PATTERNS = [
    (r"Unknown item \((.+)\)\. Please ask for help\.", r"Article inconnu (\1). Merci de demander de l'aide."),
    (r"Voucher (\S+) applied: (.+)\.", r"Bon \1 appliqué : \2."),
    (r"Unexpected (.+) kept\. Voucher (\S+) issued\.", r"\1 reçu par erreur et conservé. Bon \2 émis."),
    (r"Card declined\. Try again, or use another way to pay\.", r"Carte refusée. Réessayez ou payez autrement."),
    (r"Coin returned \(validator code (\d+)\)\.", r"Pièce rendue (code du monnayeur \1)."),
    (r"Printer problem: please note your voucher code (\S+)\.", r"Problème d'imprimante : notez votre code de bon \1."),
    (r"Not possible while (\w+)", r"Impossible pour le moment (\1)"),
    (r"Cannot cancel while (\w+)", r"Annulation impossible pour le moment (\1)"),
]


def fr(text: str) -> str:
    if text in EXACT:
        return EXACT[text]
    for pattern, repl in PATTERNS:
        if re.fullmatch(pattern, text):
            return re.sub(pattern, repl, text)
    return text


def has_french(text: str) -> bool:
    return fr(text) != text
