"""Add detected audio MIME type to recording metadata.

Revision ID: 5aa3b6d1f420
Revises: 0605ceeaefa6
Create Date: 2027-01-01
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "5aa3b6d1f420"
down_revision: Union[str, Sequence[str], None] = "0605ceeaefa6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("audio_recordings", sa.Column("mime_type", sa.String(length=100), nullable=True))


def downgrade() -> None:
    op.drop_column("audio_recordings", "mime_type")
