"""Database tables."""
from sqlalchemy import Column, String, Integer, Text

from app.database import Base


class Paper(Base):
    """A saved paper and where its files live on disk."""

    __tablename__ = "papers"

    id = Column(String, primary_key=True, index=True)
    title = Column(Text, nullable=False)
    author = Column(Text)
    link = Column(Text, unique=True, nullable=False)
    citations = Column(Integer, default=0)
    abstract = Column(Text)
    category = Column(Text)
    paper_id = Column(Text)  # e.g. arXiv id
    pdf_path = Column(Text)  # local path to the stored PDF, if downloaded
