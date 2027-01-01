"""Add transcription job state and preserve corrected transcript separately.

Revision ID: 96f83a1c420d
Revises: 5aa3b6d1f420
Create Date: 2027-01-01
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "96f83a1c420d"
down_revision: Union[str, Sequence[str], None] = "5aa3b6d1f420"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("transcripts", sa.Column("corrected_text", sa.Text(), nullable=True))
    op.add_column("transcripts", sa.Column("error_message", sa.Text(), nullable=True))
    op.execute(
        "UPDATE transcripts SET transcription_status = 'completed' "
        "WHERE transcription_status NOT IN ('pending', 'processing', 'completed', 'failed')"
    )


def downgrade() -> None:
    op.drop_column("transcripts", "error_message")
    op.drop_column("transcripts", "corrected_text")
