from .connection import get_connection
from .repository import (
  create_user,
  get_user_by_email,
  get_user_by_id,
  get_document_by_hash,
  insert_document_with_chunks,
  list_documents,
  delete_document,
  update_document_title,
  get_document_file,
  get_document_chunks,
  search_similar_chunks,
  search_hybrid_chunks,
  document_exists_for_user,
  documents_exist_for_user,
  create_conversation,
  list_conversations,
  get_conversation,
  add_documents_to_conversation,
  update_conversation,
  delete_conversation,
  list_messages,
  add_message
)
from .schema import init_db

__all__ = [
  "init_db",
  "get_connection",
  "create_user",
  "get_user_by_email",
  "get_user_by_id",
  "get_document_by_hash",
  "insert_document_with_chunks",
  "list_documents",
  "delete_document",
  "update_document_title",
  "get_document_file",
  "get_document_chunks",
  "search_similar_chunks",
  "search_hybrid_chunks",
  "document_exists_for_user",
  "documents_exist_for_user",
  "create_conversation",
  "list_conversations",
  "get_conversation",
  "add_documents_to_conversation",
  "update_conversation",
  "delete_conversation",
  "list_messages",
  "add_message"
  
]