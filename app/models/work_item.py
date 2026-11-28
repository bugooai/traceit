from sqlalchemy import (
    BigInteger, CheckConstraint, Column, DateTime, ForeignKey, Identity, Index,
    LargeBinary, MetaData, String, Table, Text, func, text,
)


metadata = MetaData()

projects = Table(
    "projects", metadata,
    Column("id", BigInteger, Identity(always=True), primary_key=True),
    Column("name", Text, nullable=False),
    Column("code", Text, nullable=False),
)
Index("projects_code_uq", func.lower(projects.c.code), unique=True)

users = Table(
    "users", metadata,
    Column("id", BigInteger, Identity(always=True), primary_key=True),
    Column("name", Text, nullable=False),
    Column("email", Text),
    Column("username", String(16), ForeignKey("auth_accounts.username", name="users_username_fk"), nullable=False),
)
Index("users_email_uq", func.lower(users.c.email), unique=True)
Index("users_username_uq", users.c.username, unique=True)

defects = Table(
    "defects", metadata,
    Column("id", BigInteger, Identity(always=True), primary_key=True),
    Column("title", Text, nullable=False),
    Column("reproduction_steps", Text),
    Column("expected_result", Text),
    Column("actual_result", Text),
    Column("project_id", BigInteger, ForeignKey("projects.id", name="defects_project_fk"), nullable=False),
    Column("assignee_id", BigInteger, ForeignKey("users.id", name="defects_assignee_fk")),
    Column("environment", Text, nullable=False),
    Column("status", Text, nullable=False, server_default=text("'open'")),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.current_timestamp()),
    Column("updated_at", DateTime(timezone=True), nullable=False, server_default=func.current_timestamp()),
    CheckConstraint("status IN ('open', 'in_progress', 'review', 'closed')", name="defects_status_check"),
)
Index("defects_project_idx", defects.c.project_id)
Index("defects_assignee_idx", defects.c.assignee_id)

defect_images = Table(
    "defect_images", metadata,
    Column("id", BigInteger, Identity(always=True), primary_key=True),
    Column("defect_id", BigInteger, ForeignKey("defects.id", ondelete="CASCADE"), nullable=False),
    Column("field", Text, nullable=False),
    Column("name", Text, nullable=False),
    Column("media_type", Text, nullable=False),
    Column("data", LargeBinary, nullable=False),
    CheckConstraint(
        "field IN ('reproduction_steps', 'expected_result', 'actual_result')", name="defect_images_field_check",
    ),
)
Index("defect_images_defect_idx", defect_images.c.defect_id, defect_images.c.id)

defect_transitions = Table(
    "defect_transitions", metadata,
    Column("id", BigInteger, Identity(always=True), primary_key=True),
    Column("defect_id", BigInteger, ForeignKey("defects.id", ondelete="CASCADE"), nullable=False),
    Column("from_status", Text),
    Column("to_status", Text, nullable=False),
    Column("actor", String(16)),
    Column("note", Text),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.current_timestamp()),
)
Index("transitions_defect_idx", defect_transitions.c.defect_id)

defect_comments = Table(
    "defect_comments", metadata,
    Column("id", BigInteger, Identity(always=True), primary_key=True),
    Column("defect_id", BigInteger, ForeignKey("defects.id", ondelete="CASCADE"), nullable=False),
    Column("author", String(16), nullable=False),
    Column("source", Text, nullable=False),
    Column("body", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.statement_timestamp()),
    CheckConstraint("source IN ('web', 'mcp')", name="defect_comments_source_check"),
)
Index("defect_comments_defect_idx", defect_comments.c.defect_id, defect_comments.c.id)

defect_comment_images = Table(
    "defect_comment_images", metadata,
    Column("id", BigInteger, Identity(always=True), primary_key=True),
    Column("comment_id", BigInteger, ForeignKey("defect_comments.id", ondelete="CASCADE"), nullable=False),
    Column("name", Text, nullable=False),
    Column("media_type", Text, nullable=False),
    Column("data", LargeBinary, nullable=False),
)
Index("defect_comment_images_comment_idx", defect_comment_images.c.comment_id, defect_comment_images.c.id)
