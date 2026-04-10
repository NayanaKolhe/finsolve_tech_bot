"""
Admin router – user management and system statistics.

All endpoints require c_level role.

Endpoints:
  GET    /admin/users         – list all users
  POST   /admin/users         – create a new user
  PUT    /admin/users/{id}    – update a user
  DELETE /admin/users/{id}    – delete a user
  GET    /admin/stats         – system statistics
"""
from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.security import hash_password
from app.database import get_db
from app.models.user import User
from app.schemas.query import AdminStatsResponse
from app.schemas.user import UserCreate, UserResponse, UserUpdate
from app.services.auth_service import (
    get_user_by_email,
    get_user_by_username,
    require_admin,
)

router = APIRouter(prefix="/admin", tags=["Admin"])


# GET /admin/users
@router.get(
    "/users",
    response_model=List[UserResponse],
    summary="List all users (admin only)",
)
async def list_users(
    skip: int = 0,
    limit: int = 100,
    conn=Depends(get_db),
    _: User = Depends(require_admin),
) -> List[UserResponse]:
    """Return a paginated list of all registered users."""
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT * FROM users ORDER BY id LIMIT %s OFFSET %s",
        (limit, skip),
    )
    rows = cursor.fetchall()
    cursor.close()
    return [
        UserResponse(
            id=r["id"],
            username=r["username"],
            email=r["email"],
            role=r["role"],
            department=r["department"],
            is_active=bool(r["is_active"]),
            created_at=r["created_at"],
        )
        for r in rows
    ]


# POST /admin/users
@router.post(
    "/users",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new user (admin only)",
)
async def create_user(
    user_data: UserCreate,
    conn=Depends(get_db),
    _: User = Depends(require_admin),
) -> UserResponse:
    """Create a new user account."""
    # Check uniqueness
    if get_user_by_username(conn, user_data.username):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Username '{user_data.username}' is already taken",
        )
    if get_user_by_email(conn, user_data.email):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Email '{user_data.email}' is already registered",
        )

    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        """
        INSERT INTO users (username, email, hashed_password, role, department, is_active)
        VALUES (%s, %s, %s, %s, %s, 1)
        """,
        (
            user_data.username,
            user_data.email,
            hash_password(user_data.password),
            user_data.role,
            user_data.department,
        ),
    )
    conn.commit()
    new_id = cursor.lastrowid

    cursor.execute("SELECT * FROM users WHERE id = %s", (new_id,))
    row = cursor.fetchone()
    cursor.close()

    return UserResponse(
        id=row["id"],
        username=row["username"],
        email=row["email"],
        role=row["role"],
        department=row["department"],
        is_active=bool(row["is_active"]),
        created_at=row["created_at"],
    )


# PUT /admin/users/{user_id}
@router.put(
    "/users/{user_id}",
    response_model=UserResponse,
    summary="Update a user (admin only)",
)
async def update_user(
    user_id: int,
    user_data: UserUpdate,
    conn=Depends(get_db),
    _: User = Depends(require_admin),
) -> UserResponse:
    """Update a user's role, department, active status, or password."""
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    row = cursor.fetchone()
    cursor.close()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User {user_id} not found",
        )

    # Check email uniqueness if updating email
    if user_data.email is not None:
        existing = get_user_by_email(conn, user_data.email)
        if existing and existing.id != user_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Email '{user_data.email}' is already registered",
            )

    # Build dynamic SET clause
    set_clauses = []
    params = []

    if user_data.email is not None:
        set_clauses.append("email = %s")
        params.append(user_data.email)
    if user_data.role is not None:
        set_clauses.append("role = %s")
        params.append(user_data.role)
    if user_data.department is not None:
        set_clauses.append("department = %s")
        params.append(user_data.department)
    if user_data.is_active is not None:
        set_clauses.append("is_active = %s")
        params.append(1 if user_data.is_active else 0)
    if user_data.password is not None:
        set_clauses.append("hashed_password = %s")
        params.append(hash_password(user_data.password))

    if set_clauses:
        params.append(user_id)
        update_cursor = conn.cursor(dictionary=True)
        update_cursor.execute(
            f"UPDATE users SET {', '.join(set_clauses)} WHERE id = %s",
            params,
        )
        conn.commit()
        update_cursor.close()

    # Fetch updated row
    fetch_cursor = conn.cursor(dictionary=True)
    fetch_cursor.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    updated_row = fetch_cursor.fetchone()
    fetch_cursor.close()

    return UserResponse(
        id=updated_row["id"],
        username=updated_row["username"],
        email=updated_row["email"],
        role=updated_row["role"],
        department=updated_row["department"],
        is_active=bool(updated_row["is_active"]),
        created_at=updated_row["created_at"],
    )


# DELETE /admin/users/{user_id}
@router.delete(
    "/users/{user_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete a user (admin only)",
)
async def delete_user(
    user_id: int,
    conn=Depends(get_db),
    current_admin: User = Depends(require_admin),
) -> dict:
    """Permanently delete a user account."""
    if user_id == current_admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete your own account",
        )

    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id FROM users WHERE id = %s", (user_id,))
    row = cursor.fetchone()
    cursor.close()

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User {user_id} not found",
        )

    del_cursor = conn.cursor()
    del_cursor.execute("DELETE FROM users WHERE id = %s", (user_id,))
    conn.commit()
    del_cursor.close()
    return {"message": f"User {user_id} deleted successfully"}


# GET /admin/stats
@router.get(
    "/stats",
    response_model=AdminStatsResponse,
    summary="System statistics (admin only)",
)
async def get_stats(
    conn=Depends(get_db),
    _: User = Depends(require_admin),
) -> AdminStatsResponse:
    """Return aggregated system statistics."""
    cursor = conn.cursor(dictionary=True)

    # Total counts
    cursor.execute("SELECT COUNT(*) AS cnt FROM users")
    total_users = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) AS cnt FROM documents")
    total_documents = cursor.fetchone()["cnt"]

    cursor.execute("SELECT COUNT(*) AS cnt FROM query_logs")
    total_queries = cursor.fetchone()["cnt"]

    # Queries per user
    cursor.execute("""
        SELECT u.username, COUNT(q.id) AS query_count
        FROM users u
        LEFT JOIN query_logs q ON q.user_id = u.id
        GROUP BY u.id, u.username
        ORDER BY u.id
    """)
    queries_per_user = [
        {"username": r["username"], "query_count": r["query_count"]}
        for r in cursor.fetchall()
    ]

    # Documents by collection
    cursor.execute("""
        SELECT collection, COUNT(*) AS cnt
        FROM documents
        GROUP BY collection
    """)
    documents_by_collection = {r["collection"]: r["cnt"] for r in cursor.fetchall()}

    # Documents by status
    cursor.execute("""
        SELECT status, COUNT(*) AS cnt
        FROM documents
        GROUP BY status
    """)
    documents_by_status = {r["status"]: r["cnt"] for r in cursor.fetchall()}

    cursor.close()

    return AdminStatsResponse(
        total_users=total_users,
        total_documents=total_documents,
        total_queries=total_queries,
        queries_per_user=queries_per_user,
        documents_by_collection=documents_by_collection,
        documents_by_status=documents_by_status,
    )
