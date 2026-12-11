from __future__ import annotations

# Methods that are intentionally stubbed for the MTProto best-effort bridge.
# Returning a clear error keeps aiogram from hanging on "unknown" vs unsupported.

STUB_METHODS: dict[str, str] = {
    # Payments / Stars
    "sendInvoice": "payments",
    "createInvoiceLink": "payments",
    "answerShippingQuery": "payments",
    "answerPreCheckoutQuery": "payments",
    "getStarTransactions": "payments",
    "refundStarPayment": "payments",
    "editUserStarSubscription": "payments",
    "sendPaidMedia": "payments",
    # Games
    "sendGame": "games",
    "setGameScore": "games",
    "getGameHighScores": "games",
    # Business
    "getBusinessConnection": "business",
    "readBusinessMessage": "business",
    "deleteBusinessMessages": "business",
    "setBusinessAccountName": "business",
    "setBusinessAccountUsername": "business",
    "setBusinessAccountBio": "business",
    # Passport
    "setPassportDataErrors": "passport",
    # Heavy inline / web apps / gifts (partial ecosystem)
    "answerWebAppQuery": "web_app",
    "savePreparedInlineMessage": "inline",
    "answerInlineQuery": "inline",
    # Gift / unique features
    "sendGift": "gifts",
    "giftPremiumSubscription": "gifts",
    "convertGiftToStars": "gifts",
}


def stub_error(method: str) -> str:
    area = STUB_METHODS.get(method, "unsupported")
    return (
        f"Method {method} is not supported by BotProxyBridge "
        f"(best-effort MTProto bridge; area={area}). "
        f"Use a direct Bot API connection for this feature."
    )
