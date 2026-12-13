PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL CHECK (length(full_name) <= 120),
    email TEXT NOT NULL UNIQUE COLLATE NOCASE CHECK (length(email) <= 190),
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'Student'
        CHECK (role IN ('Student', 'Team Leader', 'Administrator')),
    status TEXT NOT NULL DEFAULT 'Active'
        CHECK (status IN ('Active', 'Disabled')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS workspaces (
    workspace_id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_id INTEGER NOT NULL,
    title TEXT NOT NULL CHECK (length(title) <= 160),
    type TEXT NOT NULL DEFAULT 'Course'
        CHECK (type IN ('Course', 'Group Project')),
    description TEXT,
    invite_code TEXT UNIQUE CHECK (invite_code IS NULL OR length(invite_code) <= 32),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (owner_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS workspace_members (
    member_id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    member_role TEXT NOT NULL DEFAULT 'Member'
        CHECK (member_role IN ('Leader', 'Member')),
    joined_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (workspace_id, user_id),
    FOREIGN KEY (workspace_id) REFERENCES workspaces(workspace_id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS tasks (
    task_id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL,
    assigned_to INTEGER NOT NULL,
    created_by INTEGER NOT NULL,
    title TEXT NOT NULL CHECK (length(title) <= 180),
    description TEXT,
    status TEXT NOT NULL DEFAULT 'To-Do'
        CHECK (status IN ('To-Do', 'In Progress', 'Done')),
    priority TEXT NOT NULL DEFAULT 'Medium'
        CHECK (priority IN ('Low', 'Medium', 'High')),
    due_date TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (workspace_id) REFERENCES workspaces(workspace_id) ON DELETE CASCADE,
    FOREIGN KEY (assigned_to) REFERENCES users(user_id),
    FOREIGN KEY (created_by) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS resources (
    resource_id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL,
    uploaded_by INTEGER NOT NULL,
    title TEXT NOT NULL CHECK (length(title) <= 180),
    resource_type TEXT NOT NULL CHECK (resource_type IN ('File', 'Link', 'Summary')),
    category TEXT DEFAULT 'General' CHECK (category IS NULL OR length(category) <= 80),
    file_or_url TEXT NOT NULL,
    uploaded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (workspace_id) REFERENCES workspaces(workspace_id) ON DELETE CASCADE,
    FOREIGN KEY (uploaded_by) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS exam_schedules (
    exam_id INTEGER PRIMARY KEY AUTOINCREMENT,
    workspace_id INTEGER NOT NULL,
    exam_title TEXT NOT NULL CHECK (length(exam_title) <= 180),
    exam_date TEXT NOT NULL,
    notes TEXT,
    FOREIGN KEY (workspace_id) REFERENCES workspaces(workspace_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS notifications (
    notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    message TEXT NOT NULL CHECK (length(message) <= 255),
    alert_type TEXT NOT NULL CHECK (length(alert_type) <= 50),
    is_read INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0, 1)),
    sent_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_workspace_members_user
    ON workspace_members (user_id, workspace_id);
CREATE INDEX IF NOT EXISTS idx_tasks_workspace_due
    ON tasks (workspace_id, due_date);
CREATE INDEX IF NOT EXISTS idx_tasks_assignee
    ON tasks (assigned_to);
CREATE INDEX IF NOT EXISTS idx_notifications_user_sent
    ON notifications (user_id, sent_at);
CREATE INDEX IF NOT EXISTS idx_exams_workspace_date
    ON exam_schedules (workspace_id, exam_date);
