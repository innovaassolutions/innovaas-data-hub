-- Initialize TimescaleDB extension
CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;

-- Set up database for UNS Smart Maintenance time-series data
\c uns_timeseries;

-- Enable TimescaleDB extension in the database
CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;

-- Create initial user for the application
CREATE USER uns_app WITH ENCRYPTED PASSWORD 'uns_app_password';
GRANT ALL PRIVILEGES ON DATABASE uns_timeseries TO uns_app;
GRANT ALL ON SCHEMA public TO uns_app;

-- Create the uns_data table
CREATE TABLE IF NOT EXISTS uns_data (
    time TIMESTAMPTZ NOT NULL,
    topic TEXT NOT NULL,
    tag_name TEXT NOT NULL,
    value DOUBLE PRECISION,
    value_bool BOOLEAN,
    location TEXT NOT NULL,
    virtual_path TEXT NOT NULL,
    source TEXT DEFAULT 'idh-core'
);

-- Convert to hypertable for time-series optimization
SELECT create_hypertable('uns_data', 'time', if_not_exists => TRUE);

-- Grant permissions to app user
GRANT ALL ON TABLE uns_data TO uns_app;

-- Show TimescaleDB version
SELECT default_version, installed_version FROM pg_available_extensions WHERE name = 'timescaledb';