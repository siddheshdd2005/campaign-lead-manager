-- Money Friend deployed SQLite schema
-- Inspected 2026-10-08T11:28:24.785778+05:30
-- Schema only: no customer records, credentials or settings values.
PRAGMA foreign_keys = ON;

CREATE TABLE audit (
	id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36), 
	action VARCHAR(100) NOT NULL, 
	target VARCHAR(100) NOT NULL, 
	details JSON NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE campaigns (
	id VARCHAR(36) NOT NULL, 
	launch_key VARCHAR(100) NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	campaign_key VARCHAR(60) NOT NULL, 
	batch_id VARCHAR(36) NOT NULL, 
	state VARCHAR(30) NOT NULL, 
	mode VARCHAR(20) NOT NULL, 
	snapshot JSON NOT NULL, 
	default_language VARCHAR(5) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (launch_key), 
	FOREIGN KEY(batch_id) REFERENCES imports (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE conversations (
	id VARCHAR(36) NOT NULL, 
	customer_id VARCHAR(36) NOT NULL, 
	campaign_id VARCHAR(36), 
	recipient_id VARCHAR(36), 
	product VARCHAR(60) NOT NULL, 
	language VARCHAR(5) NOT NULL, 
	node VARCHAR(100) NOT NULL, 
	version INTEGER NOT NULL, 
	mode VARCHAR(20) NOT NULL, 
	state VARCHAR(30) NOT NULL, 
	answers JSON NOT NULL, 
	flow_snapshot JSON NOT NULL, 
	resume_node VARCHAR(100) NOT NULL, 
	unclear_count INTEGER NOT NULL, 
	assigned_to VARCHAR(36), 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(customer_id) REFERENCES customers (id), 
	FOREIGN KEY(campaign_id) REFERENCES campaigns (id), 
	FOREIGN KEY(recipient_id) REFERENCES recipients (id), 
	FOREIGN KEY(assigned_to) REFERENCES users (id)
);

CREATE TABLE customers (
	id VARCHAR(36) NOT NULL, 
	phone VARCHAR(20) NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	language VARCHAR(5) NOT NULL, 
	suppressed BOOLEAN NOT NULL, 
	suppression_reason TEXT NOT NULL, 
	last_campaign_at DATETIME, 
	last_inbound_at DATETIME, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (phone)
);

CREATE TABLE delivery_events (
	id VARCHAR(64) NOT NULL, 
	provider_id VARCHAR(200) NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	error TEXT NOT NULL, 
	timestamp DATETIME NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE import_rows (
	id VARCHAR(36) NOT NULL, 
	batch_id VARCHAR(36) NOT NULL, 
	row_number INTEGER NOT NULL, 
	customer_id VARCHAR(36), 
	phone VARCHAR(100) NOT NULL, 
	name VARCHAR(200) NOT NULL, 
	language VARCHAR(5) NOT NULL, 
	reason TEXT NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(batch_id) REFERENCES imports (id), 
	FOREIGN KEY(customer_id) REFERENCES customers (id)
);

CREATE TABLE imports (
	id VARCHAR(36) NOT NULL, 
	filename VARCHAR(250) NOT NULL, 
	path TEXT NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	worksheets JSON NOT NULL, 
	mapping JSON NOT NULL, 
	summary JSON NOT NULL, 
	error TEXT NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE jobs (
	id VARCHAR(36) NOT NULL, 
	dedupe_key VARCHAR(200) NOT NULL, 
	kind VARCHAR(30) NOT NULL, 
	payload JSON NOT NULL, 
	state VARCHAR(30) NOT NULL, 
	available_at DATETIME NOT NULL, 
	attempts INTEGER NOT NULL, 
	error TEXT NOT NULL, 
	claimed_at DATETIME, 
	PRIMARY KEY (id), 
	UNIQUE (dedupe_key)
);

CREATE TABLE lead_notes (
	id VARCHAR(36) NOT NULL, 
	lead_id VARCHAR(36) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	body TEXT NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(lead_id) REFERENCES leads (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE leads (
	id VARCHAR(36) NOT NULL, 
	conversation_id VARCHAR(36) NOT NULL, 
	customer_id VARCHAR(36) NOT NULL, 
	campaign_id VARCHAR(36), 
	product VARCHAR(60) NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	contact_preference VARCHAR(30) NOT NULL, 
	answers JSON NOT NULL, 
	assigned_to VARCHAR(36), 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (conversation_id), 
	FOREIGN KEY(conversation_id) REFERENCES conversations (id), 
	FOREIGN KEY(customer_id) REFERENCES customers (id), 
	FOREIGN KEY(campaign_id) REFERENCES campaigns (id), 
	FOREIGN KEY(assigned_to) REFERENCES users (id)
);

CREATE TABLE login_attempts (
	id VARCHAR(36) NOT NULL, 
	ip VARCHAR(100) NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE login_sessions (
	id VARCHAR(64) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	csrf VARCHAR(64) NOT NULL, 
	expires_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE messages (
	id VARCHAR(36) NOT NULL, 
	conversation_id VARCHAR(36), 
	customer_id VARCHAR(36) NOT NULL, 
	recipient_id VARCHAR(36), 
	direction VARCHAR(10) NOT NULL, 
	provider_id VARCHAR(200), 
	dedupe_key VARCHAR(200) NOT NULL, 
	kind VARCHAR(30) NOT NULL, 
	body TEXT NOT NULL, 
	payload JSON NOT NULL, 
	state VARCHAR(30) NOT NULL, 
	error TEXT NOT NULL, 
	attempts INTEGER NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(conversation_id) REFERENCES conversations (id), 
	FOREIGN KEY(customer_id) REFERENCES customers (id), 
	FOREIGN KEY(recipient_id) REFERENCES recipients (id), 
	UNIQUE (provider_id), 
	UNIQUE (dedupe_key)
);

CREATE TABLE recipients (
	id VARCHAR(36) NOT NULL, 
	campaign_id VARCHAR(36) NOT NULL, 
	customer_id VARCHAR(36) NOT NULL, 
	language VARCHAR(5) NOT NULL, 
	state VARCHAR(30) NOT NULL, 
	reason TEXT NOT NULL, 
	responded BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (campaign_id, customer_id), 
	FOREIGN KEY(campaign_id) REFERENCES campaigns (id), 
	FOREIGN KEY(customer_id) REFERENCES customers (id)
);

CREATE TABLE settings (
	"key" VARCHAR(100) NOT NULL, 
	value JSON NOT NULL, 
	PRIMARY KEY ("key")
);

CREATE TABLE template_bindings (
	id VARCHAR(36) NOT NULL, 
	campaign_key VARCHAR(60) NOT NULL, 
	language VARCHAR(5) NOT NULL, 
	template_name VARCHAR(100) NOT NULL, 
	meta_language VARCHAR(20) NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	media_id VARCHAR(100) NOT NULL, 
	checked_at DATETIME, 
	match_error TEXT NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (campaign_key, language)
);

CREATE TABLE users (
	id VARCHAR(36) NOT NULL, 
	email VARCHAR(254) NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	password_hash TEXT NOT NULL, 
	role VARCHAR(20) NOT NULL, 
	active BOOLEAN NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (email)
);

CREATE TABLE webhook_events (
	id VARCHAR(64) NOT NULL, 
	payload JSON NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
);

CREATE INDEX ix_conversations_updated_at ON conversations (updated_at);

CREATE INDEX ix_conversations_customer_id ON conversations (customer_id);

CREATE INDEX ix_delivery_events_provider_id ON delivery_events (provider_id);

CREATE INDEX ix_import_rows_batch_id ON import_rows (batch_id);

CREATE INDEX ix_jobs_available_at ON jobs (available_at);

CREATE INDEX ix_jobs_state ON jobs (state);

CREATE INDEX ix_lead_notes_lead_id ON lead_notes (lead_id);

CREATE INDEX ix_login_attempts_ip ON login_attempts (ip);

CREATE INDEX ix_messages_conversation_id ON messages (conversation_id);

CREATE INDEX ix_messages_customer_id ON messages (customer_id);

CREATE INDEX ix_recipients_customer_id ON recipients (customer_id);

CREATE INDEX ix_recipients_campaign_id ON recipients (campaign_id);
