-- YouLogiX • PostgreSQL • Schéma de référence à traduire en migrations Alembic.
-- À exécuter une seule fois dans une base vide. Les transactions métier sont dans les services.
BEGIN;
CREATE TABLE zones (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name varchar(100) NOT NULL CHECK (btrim(name) <> ''),
    postal_code varchar(12) NOT NULL CHECK (btrim(postal_code) <> ''),
    UNIQUE (name, postal_code)
);

CREATE TABLE senders (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    last_name varchar(80) NOT NULL CHECK (btrim(last_name) <> ''),
    first_name varchar(80) NOT NULL CHECK (btrim(first_name) <> ''),
    email varchar(254),
    phone varchar(24) NOT NULL CHECK (btrim(phone) <> ''),
    address varchar(250) NOT NULL CHECK (btrim(address) <> '')
);

CREATE TABLE recipients (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    last_name varchar(80) NOT NULL CHECK (btrim(last_name) <> ''),
    first_name varchar(80) NOT NULL CHECK (btrim(first_name) <> ''),
    email varchar(254),
    phone varchar(24) NOT NULL CHECK (btrim(phone) <> ''),
    address varchar(250) NOT NULL CHECK (btrim(address) <> '')
);

CREATE TABLE drivers (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    last_name varchar(80) NOT NULL CHECK (btrim(last_name) <> ''),
    first_name varchar(80) NOT NULL CHECK (btrim(first_name) <> ''),
    phone varchar(24) NOT NULL CHECK (btrim(phone) <> ''),
    vehicle varchar(100) NOT NULL CHECK (btrim(vehicle) <> ''),
    zone_id bigint NOT NULL REFERENCES zones(id) ON DELETE RESTRICT
);

CREATE TABLE parcels (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sender_id bigint NOT NULL REFERENCES senders(id) ON DELETE RESTRICT,
    recipient_id bigint NOT NULL REFERENCES recipients(id) ON DELETE RESTRICT,
    zone_id bigint NOT NULL REFERENCES zones(id) ON DELETE RESTRICT,
    driver_id bigint REFERENCES drivers(id) ON DELETE RESTRICT,
    description varchar(500) NOT NULL CHECK (btrim(description) <> ''),
    weight_kg numeric(9,3) NOT NULL CHECK (weight_kg > 0 AND weight_kg < 1000000),
    destination_city varchar(100) NOT NULL CHECK (btrim(destination_city) <> ''),
    priority varchar(8) NOT NULL DEFAULT 'normal' CHECK (priority IN ('low','normal','high')),
    status varchar(16) NOT NULL DEFAULT 'created'
        CHECK (status IN ('created','collected','in_stock','in_transit','delivered')),
    created_at timestamptz NOT NULL DEFAULT now(),
    archived_at timestamptz,
    CHECK (status = 'created' OR driver_id IS NOT NULL),
    CHECK (archived_at IS NULL OR (status = 'created' AND driver_id IS NULL)),
    UNIQUE (id, sender_id)
);

CREATE TABLE status_history (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    parcel_id bigint NOT NULL REFERENCES parcels(id) ON DELETE RESTRICT,
    old_status varchar(16),
    new_status varchar(16) NOT NULL,
    changed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    driver_id bigint REFERENCES drivers(id) ON DELETE RESTRICT,
    CONSTRAINT ck_history_step CHECK (
       (old_status IS NULL AND new_status = 'created' AND driver_id IS NULL)
       OR
       (old_status IS NOT NULL AND driver_id IS NOT NULL AND
         (old_status, new_status) IN (('created','collected'),('collected','in_stock'),
                                  ('in_stock','in_transit'),('in_transit','delivered')))
    ),
    UNIQUE (parcel_id, new_status),
    UNIQUE (id, parcel_id)
);

CREATE TABLE notifications (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    history_id bigint NOT NULL UNIQUE,
    parcel_id bigint NOT NULL,
    sender_id bigint NOT NULL,
    message varchar(250) NOT NULL CHECK (btrim(message) <> ''),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    read_at timestamptz,
    FOREIGN KEY (history_id, parcel_id) REFERENCES status_history(id, parcel_id) ON DELETE RESTRICT,
    FOREIGN KEY (parcel_id, sender_id) REFERENCES parcels(id, sender_id) ON DELETE RESTRICT
);

CREATE INDEX drivers_zone_idx ON drivers (zone_id);
CREATE INDEX parcels_sender_idx ON parcels (sender_id, id DESC);
CREATE INDEX parcels_recipient_idx ON parcels (recipient_id, id DESC);
CREATE INDEX parcels_driver_idx ON parcels (driver_id, id DESC);
CREATE INDEX parcels_zone_idx ON parcels (zone_id, id DESC);
CREATE INDEX parcels_active_status_idx ON parcels (status, id DESC) WHERE archived_at IS NULL;
CREATE INDEX history_order_idx ON status_history (parcel_id, changed_at, id);
CREATE INDEX history_driver_idx ON status_history (driver_id);
CREATE INDEX notifications_sender_idx ON notifications (sender_id, id DESC);
CREATE INDEX notifications_unread_idx ON notifications (sender_id, id DESC) WHERE read_at IS NULL;
CREATE INDEX notifications_parcel_idx ON notifications (parcel_id);
COMMIT;
