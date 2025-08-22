-- Initialize Database for Distributed Log Aggregator
-- This script creates the necessary tables and initial data

-- Create extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create tenants table
CREATE TABLE IF NOT EXISTS tenants (
    id VARCHAR(50) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    api_key VARCHAR(255) UNIQUE NOT NULL,
    rate_limit_per_minute INTEGER DEFAULT 1000,
    rate_limit_burst INTEGER DEFAULT 100,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN DEFAULT TRUE,
    retention_days INTEGER DEFAULT 30
);

-- Create saved_queries table
CREATE TABLE IF NOT EXISTS saved_queries (
    id VARCHAR(36) PRIMARY KEY DEFAULT uuid_generate_v4()::text,
    tenant_id VARCHAR(50) NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    query_string TEXT NOT NULL,
    schedule VARCHAR(100), -- Cron expression
    notification_webhook VARCHAR(500),
    notification_email VARCHAR(255),
    threshold INTEGER,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_run TIMESTAMP
);

-- Create log_metadata table
CREATE TABLE IF NOT EXISTS log_metadata (
    id VARCHAR(36) PRIMARY KEY DEFAULT uuid_generate_v4()::text,
    tenant_id VARCHAR(50) NOT NULL,
    stream_id VARCHAR(255) UNIQUE NOT NULL,
    index_name VARCHAR(255) NOT NULL,
    ingested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    indexed_at TIMESTAMP,
    status VARCHAR(50) DEFAULT 'ingested' -- ingested, indexed, failed
);

-- Create indexes for better performance
CREATE INDEX IF NOT EXISTS idx_tenants_api_key ON tenants(api_key);
CREATE INDEX IF NOT EXISTS idx_tenants_active ON tenants(is_active);
CREATE INDEX IF NOT EXISTS idx_saved_queries_tenant ON saved_queries(tenant_id);
CREATE INDEX IF NOT EXISTS idx_saved_queries_active ON saved_queries(is_active);
CREATE INDEX IF NOT EXISTS idx_log_metadata_tenant ON log_metadata(tenant_id);
CREATE INDEX IF NOT EXISTS idx_log_metadata_stream ON log_metadata(stream_id);
CREATE INDEX IF NOT EXISTS idx_log_metadata_status ON log_metadata(status);
CREATE INDEX IF NOT EXISTS idx_log_metadata_timestamp ON log_metadata(ingested_at);

-- Insert default tenant
INSERT INTO tenants (id, name, api_key, rate_limit_per_minute, rate_limit_burst, retention_days) 
VALUES (
    'default',
    'Default Tenant',
    'sk-' || encode(gen_random_bytes(32), 'hex'),
    1000,
    100,
    30
) ON CONFLICT (id) DO NOTHING;

-- Insert sample saved queries
INSERT INTO saved_queries (tenant_id, name, description, query_string, schedule, threshold, notification_webhook, is_active) 
VALUES 
(
    'default',
    'High Error Rate',
    'Alert when error rate exceeds threshold',
    'level:ERROR',
    '*/5 * * * *',
    10,
    'https://hooks.slack.com/sample',
    TRUE
),
(
    'default',
    'Database Connection Issues',
    'Monitor database connection failures',
    'message:"connection timeout" OR message:"connection refused"',
    '*/10 * * * *',
    5,
    'https://hooks.slack.com/sample',
    TRUE
),
(
    'default',
    'Authentication Failures',
    'Track failed login attempts',
    'message:"authentication failed" OR message:"login failed"',
    '*/15 * * * *',
    20,
    NULL,
    FALSE
) ON CONFLICT DO NOTHING;

-- Create function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Create triggers for updated_at
CREATE TRIGGER update_tenants_updated_at BEFORE UPDATE ON tenants
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_saved_queries_updated_at BEFORE UPDATE ON saved_queries
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Grant permissions (adjust as needed for your setup)
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO postgres;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO postgres;

-- Create a view for recent activity
CREATE OR REPLACE VIEW recent_activity AS
SELECT 
    'query' as activity_type,
    sq.name as description,
    sq.created_at as timestamp,
    sq.tenant_id
FROM saved_queries sq
UNION ALL
SELECT 
    'log' as activity_type,
    'Log ingested' as description,
    lm.ingested_at as timestamp,
    lm.tenant_id
FROM log_metadata lm
ORDER BY timestamp DESC;

-- Create a function to get tenant statistics
CREATE OR REPLACE FUNCTION get_tenant_stats(tenant_id_param VARCHAR(50))
RETURNS TABLE (
    total_logs BIGINT,
    total_queries BIGINT,
    active_queries BIGINT,
    last_activity TIMESTAMP
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        COUNT(lm.id)::BIGINT as total_logs,
        COUNT(sq.id)::BIGINT as total_queries,
        COUNT(CASE WHEN sq.is_active THEN 1 END)::BIGINT as active_queries,
        GREATEST(MAX(lm.ingested_at), MAX(sq.updated_at)) as last_activity
    FROM tenants t
    LEFT JOIN log_metadata lm ON t.id = lm.tenant_id
    LEFT JOIN saved_queries sq ON t.id = sq.tenant_id
    WHERE t.id = tenant_id_param
    GROUP BY t.id;
END;
$$ LANGUAGE plpgsql;
