import sqlite3

from flask import current_app

from ..db import get_record, insert_record, list_equipment, transaction

# Sprint 3 additions drafted with OpenAI Codex for
# Jake Crawford and John Pannell. Pending their review.

REQUIRED_FIELDS = ("name", "category", "description", "asset_id")
MAX_LENGTH = 200


class EquipmentError(ValueError):
    """Invalid equipment information or an invalid status change."""


class EquipmentNotFound(EquipmentError):
    """The selected equipment does not exist."""


def _db_path():
    return current_app.config["DATABASE"]


# Existing equipment registration.
def clean_form(form):
    data = {
        field: (form.get(field) or "").strip()
        for field in REQUIRED_FIELDS
    }

    missing = [
        field.replace("_", " ")
        for field, value in data.items()
        if not value
    ]

    if missing:
        raise EquipmentError(
            "Please fill in: " + ", ".join(missing) + "."
        )

    if any(
        len(value) > MAX_LENGTH
        for key, value in data.items()
        if key != "description"
    ):
        raise EquipmentError(
            f"Name, category, and asset ID must be under "
            f"{MAX_LENGTH} characters."
        )

    return data


def register_equipment(form):
    data = clean_form(form)

    try:
        with transaction(_db_path()) as connection:
            return insert_record(
                connection,
                "equipment",
                status="available",
                **data,
            )

    except sqlite3.IntegrityError as err:
        if "asset_id" in str(err):
            raise EquipmentError(
                f"Asset ID {data['asset_id']} is already registered. "
                "Use a unique asset ID."
            ) from err
        raise


def get_catalog():
    with transaction(_db_path()) as connection:
        return list_equipment(connection)


# Shared helper for Requirements 17, 20, and 27.
def get_equipment(equipment_id):
    with transaction(_db_path()) as connection:
        return get_record(connection, "equipment", equipment_id)


# Requirement 17: Change repair availability.
def set_repair_status(equipment_id, status):
    with transaction(_db_path()) as connection:
        connection.execute("BEGIN IMMEDIATE")

        equipment = get_record(
            connection, "equipment", equipment_id
        )

        if equipment is None:
            raise EquipmentNotFound(
                "That equipment item does not exist."
            )

        if status not in ("maintenance", "available"):
            raise EquipmentError(
                "Choose under repair or available after repair."
            )

        active_loan = connection.execute(
            """
            SELECT 1
            FROM loans
            WHERE equipment_id = ?
              AND status = 'checked_out'
            """,
            (equipment_id,),
        ).fetchone()

        if active_loan or equipment["status"] == "checked_out":
            raise EquipmentError(
                "Record the equipment's return before changing "
                "its repair availability."
            )

        if status == "available":
            if equipment["status"] != "maintenance":
                raise EquipmentError(
                    "Only equipment under repair can be "
                    "released from repair."
                )

            condition = (
                equipment["condition"]
                .strip()
                .lower()
                .replace(" ", "_")
            )

            if condition in ("damaged", "needs_repair"):
                raise EquipmentError(
                    "Update the equipment condition after repair "
                    "before marking it available."
                )

        connection.execute(
            "UPDATE equipment SET status = ? WHERE id = ?",
            (status, equipment_id),
        )

        saved = get_record(
            connection, "equipment", equipment_id
        )

    return saved


# Requirement 20: Edit existing equipment information.
def update_equipment(equipment_id, form):
    fields = ("name", "category", "description", "condition")

    data = {
        field: (form.get(field) or "").strip()
        for field in fields
    }

    with transaction(_db_path()) as connection:
        connection.execute("BEGIN IMMEDIATE")

        if get_record(connection, "equipment", equipment_id) is None:
            raise EquipmentNotFound(
                "That equipment item does not exist."
            )

        missing = [
            field for field, value in data.items() if not value
        ]

        if missing:
            raise EquipmentError(
                "Please fill in: " + ", ".join(missing) + "."
            )

        if any(
            len(data[field]) > MAX_LENGTH
            for field in ("name", "category", "condition")
        ):
            raise EquipmentError(
                f"Name, category, and condition must be "
                f"{MAX_LENGTH} characters or fewer."
            )

        # Only these four fields can change.
        # Asset ID and availability are preserved.
        connection.execute(
            """
            UPDATE equipment
            SET name = ?,
                category = ?,
                description = ?,
                condition = ?
            WHERE id = ?
            """,
            (
                data["name"],
                data["category"],
                data["description"],
                data["condition"],
                equipment_id,
            ),
        )

        saved = get_record(
            connection, "equipment", equipment_id
        )

    return saved


# Requirement 27: Retrieve equipment history with privacy checks.
def get_equipment_history(equipment_id, viewer):
    if viewer is None or viewer.get("role") not in ("staff", "student"):
        return []

    is_staff = viewer["role"] == "staff"

    # SQL fragments are selected internally.
    # User-supplied values are passed as bound parameters.
    student_column = ", u.name AS student_name" if is_staff else ""
    student_join = (
        " JOIN users AS u ON u.id = h.user_id"
        if is_staff else ""
    )
    owner_filter = "" if is_staff else " AND h.user_id = ?"

    parameters = (
        (equipment_id,)
        if is_staff
        else (equipment_id, viewer["id"])
    )

    with transaction(_db_path()) as connection:
        connection.execute("BEGIN")

        reservations = connection.execute(
            f"""
            SELECT
                'Reservation' AS type,
                h.id,
                h.created_at AS activity_date,
                h.pickup_date AS start_date,
                h.return_date AS end_date,
                NULL AS actual_return_date,
                h.status{student_column}
            FROM reservations AS h{student_join}
            WHERE h.equipment_id = ?{owner_filter}
            """,
            parameters,
        ).fetchall()

        loans = connection.execute(
            f"""
            SELECT
                'Loan' AS type,
                h.id,
                COALESCE(
                    h.actual_return_date,
                    h.checkout_date
                ) AS activity_date,
                h.checkout_date AS start_date,
                h.due_date AS end_date,
                h.actual_return_date,
                h.status{student_column}
            FROM loans AS h{student_join}
            WHERE h.equipment_id = ?{owner_filter}
            """,
            parameters,
        ).fetchall()

    history = [
        dict(row)
        for row in (*reservations, *loans)
    ]

    return sorted(
        history,
        key=lambda row: (
            row["activity_date"],
            row["type"],
            row["id"],
        ),
        reverse=True,
    )
