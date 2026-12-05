from ipaddress import IPv4Network, ip_network
from typing import Annotated, Literal

from aiogram.webhook.security import DEFAULT_TELEGRAM_NETWORKS
from pydantic import (
    AnyHttpUrl,
    BaseModel,
    Field,
    FilePath,
    SecretStr,
    ValidationInfo,
    computed_field,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict


class OfdServerConfig(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9_-]{1,36}$")
    name: str = Field(min_length=1, max_length=80)
    url: AnyHttpUrl
    access_token: SecretStr | None = None
    entity_host: str = Field(default="telegram.org", pattern=r"^[a-zA-Z0-9.-]+$")
    web_url: AnyHttpUrl | None = None

    @field_validator("access_token")
    @classmethod
    def validate_token(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None:
            token = value.get_secret_value()
            if not token or any(map(str.isspace, token)):
                raise ValueError("OFD access token must be non-empty and contain no whitespace")
        return value


class Config(BaseSettings):
    token: str = "12345:ABCDEFG"

    username: str | None = None
    discord_token: SecretStr | None = None
    discord_guild_id: int | None = Field(default=None, gt=0)

    owner_id: int | None = None
    operators: list[int] = []

    mode: Literal["bot", "discord", "scheduler", "nostart", "rest"] = "bot"
    instance_name: str = "development"
    dev_reload: bool = False  # Enable hot-reload for development (watches file changes)

    mongo_host: str = "mongodb://localhost"
    mongo_port: int = 27017
    mongo_db: str = "sophie"
    mongo_allow_index_dropping: bool = False
    mongo_skip_indexes: bool = False
    mongo_use_replica_set: bool = False  # Set to True for transaction support

    # Migration configuration
    run_migrations_on_startup: bool = True
    migrations_path: str = "sophie_bot/db/migrations"
    migration_mode: Literal["auto", "manual"] = "auto"
    migration_use_transactions: bool = False  # Requires MongoDB replica set
    migration_batch_size: int = 1000  # For large collections
    migration_timeout_seconds: int = 3600  # 1 hour timeout per migration

    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_username: str | None = None
    redis_password: str | None = None
    redis_db_fsm: int = 1
    redis_db_states: int = 2
    redis_db_schedule: int = 3

    antispam_cas_api_key: SecretStr | None = None
    antispam_cas_export_url: AnyHttpUrl | None = None
    antispam_cas_lookup_fallback: bool = True
    antispam_ofd_url: AnyHttpUrl | None = None
    antispam_ofd_api_key: SecretStr | None = None
    antispam_ofd_name: str = "Open Federation"
    antispam_ofd_id: str = "default"
    antispam_ofd_web_url: AnyHttpUrl | None = None
    antispam_ofd_entity_host: str = "telegram.org"
    antispam_ofd_servers: list[OfdServerConfig] = Field(default_factory=list)

    botapi_server: AnyHttpUrl | None = None

    # Debugging
    # off = no debug, normal = debug logging, high = debug + mongo logs + debug middlewares
    debug_mode: Literal["off", "normal", "high"] = "off"
    memory_debug: bool = False  # Memory leaks debugging

    modules_load: list[str] = ["*"]
    modules_not_load: list[str] = []

    webhooks_enable: bool = False
    webhooks_listen: str = "127.0.0.1"
    webhooks_port: int = 8080
    webhooks_path: str = "/"
    webhooks_https_certificate: FilePath | None = None
    webhooks_https_certificate_key: FilePath | None = None
    webhooks_filter_ips: bool = False
    webhooks_allowed_networks: Annotated[list[IPv4Network], Field(validate_default=True)] = [IPv4Network("127.0.0.0/8")]
    webhooks_secret_token: str | None = None
    webhooks_handle_in_background: bool = True

    # IPs of trusted reverse proxies; only these may set X-Real-IP / X-Forwarded-For
    trusted_proxies: list[str] = ["127.0.0.1"]

    api_listen: str = "127.0.0.1"
    api_port: int = 8075
    api_jwt_secret: str = "change_me_in_production"
    api_operator_token: str | None = "test"
    api_access_token_expire_minutes: int = Field(default=15, gt=0)
    api_cookie_secure: bool | None = None
    api_access_cookie_name: str = "sophie_access"
    api_refresh_cookie_name: str = "sophie_refresh"
    api_cors_origins: list[str] = ["*"]

    # Kill switch for the MessageOrigin discriminator workaround (see utils/update_sanitizer.py).
    # Lives here rather than in feature_flags because it runs inside the synchronous JSON hook,
    # where the async Redis-backed flag API cannot be awaited.
    updates_sanitize_message_origin: bool = True

    commands_prefix: str = "/!"
    commands_ignore_case: bool = True
    commands_ignore_mention: bool = False
    commands_ignore_forwarded: bool = True
    commands_ignore_code: bool = True

    sentry_url: AnyHttpUrl | None = None
    sentry_enable_logs: bool = True
    sentry_enable_metrics: bool = True
    sentry_traces_sample_rate: float | None = 1.0
    sentry_profile_session_sample_rate: float | None = 0.2

    devs_managed_languages: list[str] = ["en_US"]
    # A list of languages that are managed by developers; Will disable
    # showing percent of it and won't suggest to help to translate it on crowdin.
    translation_url: str = "https://crowdin.com/project/sophiebot"
    support_link: str = "https://t.me/SophieSupport"
    news_channel: str = "https://t.me/SophieNEWS"
    wiki_link: str = "https://sophie-wiki.orangefox.tech/"
    wiki_modules_link: str = "https://sophie-wiki.orangefox.tech/modules/"
    privacy_link: str = "https://sophie-wiki.orangefox.tech/Privacy%20policy"

    help_featured_module: str = "ai"

    default_locale: str = "en_US"

    # Deploy templates always set ENVIRONMENT explicitly (deploy/templates/*.env.j2), so this default is
    # only ever used by local checkouts and CI. It must not be "production", or the production safety
    # checks below would reject every unconfigured dev run.
    environment: str = "development"

    proxy_enable: bool = False
    proxy_stable_instance_url: str = "http://host.container.internal:8071"
    proxy_beta_instance_url: str = "http://host.container.internal:8072"

    tavily_api_key: str = ""
    kagi_api_key: str = ""
    tinyfish_api_key: str = ""

    gitlab_token: str | None = None
    gitlab_project_id: str | None = None  # GitLab project ID or URL-encoded path

    ai_autotrans_lowmem: bool = False
    ai_request_timeout_seconds: float = Field(default=15, gt=0)

    # Metrics configuration
    metrics_enable: bool = True
    metrics_sample_ratio: float = 1.0

    model_config = SettingsConfigDict(
        env_parse_none_str="None", env_file="data/config.env", env_file_encoding="utf-8", extra="ignore"
    )

    @field_validator("trusted_proxies")
    @classmethod
    def validate_trusted_proxies(cls, proxies: list[str]) -> list[str]:
        for proxy in proxies:
            ip_network(proxy, strict=False)
        return proxies

    @computed_field
    @property
    def bot_id(self) -> int:
        return int(self.token.split(":")[0])

    @computed_field
    @property
    def security_log_file(self) -> str:
        return f"data/security.{self.instance_name}.{self.bot_id}.log.txt"

    @property
    def secure_api_cookies(self) -> bool:
        if self.api_cookie_secure is not None:
            return self.api_cookie_secure
        return self.environment in ("production", "staging")

    # Production deploys set ENVIRONMENT to "production" (rest) or "production-<flavour>" (beta, stable,
    # scheduler). Matching the prefix rather than the exact string keeps a future "production-<something>"
    # guarded by default instead of silently unguarded. See deploy/templates/*.env.j2.
    @property
    def is_production(self) -> bool:
        return self.environment.startswith("production")

    # The REST API is the only thing that reads api_jwt_secret / api_operator_token / api_cors_origins,
    # and it only runs in "rest" mode (see sophie_bot/__main__.py).
    @property
    def serves_rest_api(self) -> bool:
        return self.mode == "rest"

    # Full runtime log file. Captures every log record so AI agents can trace
    # what happened during development. Truncated on every (re)start, including
    # dev hot-reloads, so it always reflects only the current run.
    runtime_log_file: str = "data/runtime.logs"

    @field_validator(
        "antispam_cas_api_key",
        "antispam_cas_export_url",
        "antispam_ofd_url",
        "antispam_ofd_api_key",
        "antispam_ofd_web_url",
        mode="before",
    )
    @classmethod
    def empty_antispam_str_as_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def resolved_antispam_ofd_servers(self) -> tuple[OfdServerConfig, ...]:
        servers = list(self.antispam_ofd_servers)
        if self.antispam_ofd_url is not None:
            servers.insert(
                0,
                OfdServerConfig(
                    id=self.antispam_ofd_id,
                    name=self.antispam_ofd_name,
                    url=self.antispam_ofd_url,
                    access_token=self.antispam_ofd_api_key,
                    entity_host=self.antispam_ofd_entity_host,
                    web_url=self.antispam_ofd_web_url,
                ),
            )
        return tuple(servers)

    @model_validator(mode="after")
    def validate_antispam_ofd_servers(self) -> "Config":
        servers = self.resolved_antispam_ofd_servers
        if len({server.id for server in servers}) != len(servers):
            raise ValueError("OFD server IDs must be unique")
        return self

    @field_validator("redis_username")
    @classmethod
    def validate_redis_username(cls, v: str | None) -> str | None:
        if v and v.startswith('"') and v.endswith('"'):
            return v[1:-1]
        return v

    @field_validator("operators", mode="before")
    @classmethod
    def validate_operators(cls, v: list[int] | None, info: ValidationInfo) -> list[int]:
        owner_id = info.data.get("owner_id")

        if not v:
            return [owner_id] if owner_id else []

        if owner_id and owner_id not in v:
            v.append(owner_id)
        return v

    # Runs as a model validator rather than per-field validators: `environment` is declared after the
    # fields it guards, and a field_validator's ValidationInfo.data only holds fields validated before it.
    # Scoped to REST deploys because only they read — and provision — these settings; the bot, scheduler
    # and stable env files set no API_* vars, so enforcing there would fail their boot on defaults they
    # never use.
    @model_validator(mode="after")
    def validate_production_safety(self) -> "Config":
        if not (self.is_production and self.serves_rest_api):
            return self

        if self.api_jwt_secret == "change_me_in_production":
            raise ValueError("api_jwt_secret must be changed in production")

        if self.api_operator_token == "test":
            raise ValueError("api_operator_token must be changed in production")

        if "*" in self.api_cors_origins:
            raise ValueError("api_cors_origins must not contain '*' in production")

        # Browsers always send a scheme in Origin, so a bare hostname silently matches nothing
        # and blocks every real request instead of failing at startup.
        schemeless = [origin for origin in self.api_cors_origins if not origin.startswith(("http://", "https://"))]
        if schemeless:
            raise ValueError(f"api_cors_origins entries must include a scheme, got: {', '.join(schemeless)}")

        # Operator login resolves the owner to mint its token, so an unset owner_id turns every
        # operator login into a 500 that only shows up at call time.
        if not self.owner_id:
            raise ValueError("owner_id must be set in production")

        return self

    @field_validator("webhooks_allowed_networks")
    @classmethod
    def add_telegram_networks(cls, v: list[IPv4Network]) -> list[IPv4Network]:
        v.extend(DEFAULT_TELEGRAM_NETWORKS)
        return v


CONFIG = Config()
