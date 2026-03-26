-- Vizbot API Database Schema
-- Auto-generated from SQLAlchemy models
-- Last updated: 2026-03-11

CREATE TABLE organizations (
	id UUID NOT NULL,
	name VARCHAR(255) NOT NULL,
	slug VARCHAR(255) NOT NULL,
	plan VARCHAR(50) NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (slug)
);

CREATE TABLE users (
	id UUID NOT NULL,
	auth0_id VARCHAR(255) NOT NULL,
	email VARCHAR(255) NOT NULL,
	name VARCHAR(255),
	avatar_url VARCHAR(2048),
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (email)
);

CREATE TABLE invitations (
	id UUID NOT NULL,
	org_id UUID NOT NULL,
	email VARCHAR(255) NOT NULL,
	role VARCHAR(50) NOT NULL,
	invited_by UUID NOT NULL,
	status VARCHAR(50) NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_invitations_org_id_email UNIQUE (org_id, email),
	FOREIGN KEY(org_id) REFERENCES organizations (id),
	FOREIGN KEY(invited_by) REFERENCES users (id)
);

CREATE TABLE org_members (
	id UUID NOT NULL,
	org_id UUID NOT NULL,
	user_id UUID NOT NULL,
	role VARCHAR(50) NOT NULL,
	invited_by UUID,
	joined_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	UNIQUE (org_id, user_id),
	FOREIGN KEY(org_id) REFERENCES organizations (id),
	FOREIGN KEY(user_id) REFERENCES users (id),
	FOREIGN KEY(invited_by) REFERENCES users (id)
);

CREATE TABLE projects (
	id UUID NOT NULL,
	org_id UUID NOT NULL,
	name VARCHAR(255) NOT NULL,
	description TEXT,
	asset_type VARCHAR(50) NOT NULL,
	capture_config JSONB,
	created_by UUID NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(created_by) REFERENCES users (id)
);

CREATE TABLE images (
	id UUID NOT NULL,
	project_id UUID NOT NULL,
	org_id UUID NOT NULL,
	filename VARCHAR(500) NOT NULL,
	s3_key VARCHAR(1000) NOT NULL,
	width INTEGER,
	height INTEGER,
	mime_type VARCHAR(100),
	file_size_bytes INTEGER,
	status VARCHAR(50) NOT NULL,
	uploaded_by VARCHAR(255) NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(project_id) REFERENCES projects (id) ON DELETE CASCADE
);

CREATE TABLE jobs (
	id UUID NOT NULL,
	project_id UUID NOT NULL,
	org_id UUID NOT NULL,
	title VARCHAR(255) NOT NULL,
	status VARCHAR(50) NOT NULL,
	assigned_to UUID NOT NULL,
	due_date TIMESTAMP WITHOUT TIME ZONE,
	location TEXT,
	instructions TEXT,
	submissions JSONB,
	created_by UUID NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(project_id) REFERENCES projects (id) ON DELETE CASCADE,
	FOREIGN KEY(assigned_to) REFERENCES users (id),
	FOREIGN KEY(created_by) REFERENCES users (id)
);

CREATE TABLE annotations (
	id UUID NOT NULL,
	image_id UUID NOT NULL,
	org_id UUID NOT NULL,
	label VARCHAR(255) NOT NULL,
	annotation_type VARCHAR(50) NOT NULL,
	data JSONB NOT NULL,
	created_by VARCHAR(255) NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(image_id) REFERENCES images (id) ON DELETE CASCADE
);
