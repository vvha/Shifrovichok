-- =========================================
-- Таблица clients
-- =========================================

CREATE TABLE IF NOT EXISTS clients (
    id SERIAL PRIMARY KEY,
    tg_id BIGINT NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- =========================================
-- Таблица vpn_subscriptions
-- =========================================

CREATE TABLE IF NOT EXISTS vpn_subscriptions (
    id SERIAL PRIMARY KEY,

    uid INTEGER NOT NULL UNIQUE,
    sub_uuid VARCHAR(255) NOT NULL UNIQUE,
    sub_id VARCHAR(255) NOT NULL UNIQUE,

    issued_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,

    is_active BOOLEAN NOT NULL DEFAULT TRUE,

    CONSTRAINT fk_vpn_subscriptions_client
        FOREIGN KEY (uid)
        REFERENCES clients (id)
        ON DELETE CASCADE
);

-- =========================================
-- Индексы (опционально, но рекомендуется)
-- =========================================

CREATE INDEX IF NOT EXISTS idx_clients_tg_id
    ON clients (tg_id);

CREATE INDEX IF NOT EXISTS idx_vpn_subscriptions_expires_at
    ON vpn_subscriptions (expires_at);

CREATE INDEX IF NOT EXISTS idx_vpn_subscriptions_is_active
    ON vpn_subscriptions (is_active);
