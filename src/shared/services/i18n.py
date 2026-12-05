from sophie_bot.utils.i18n import I18nNew
from src.shared.config import CONFIG

i18n = I18nNew(path="locales", domain="sophie", default_locale=CONFIG.default_locale)
i18n.set_current(i18n)
