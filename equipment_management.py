def set_repair_status(equipment_id, status):
    """Mark equipment under repair or make it available after repair."""

    with transaction(_db_path()) as connection:
        # Lock before checking/updating so another operation cannot
        # check out the item halfway through this change.
        connection.execute("BEGIN IMMEDIATE")

        # Find the selected equipment.
        equipment = get_record(connection, "equipment", equipment_id)

        if equipment is None:
            raise EquipmentNotFound("That equipment item does not exist.")

        # Only accept the two statuses used by the repair controls.
        if status not in ("maintenance", "available"):
            raise EquipmentError(
                "Choose under repair or available after repair."
            )

        # Check whether someone currently has the equipment checked out.
        active_loan = connection.execute("""
            SELECT 1
            FROM loans
            WHERE equipment_id = ?
              AND status = 'checked_out'
        """, (equipment_id,)).fetchone()

        if active_loan or equipment["status"] == "checked_out":
            raise EquipmentError(
                "Record the equipment's return before changing "
                "its repair availability."
            )

        # Before releasing an item from repair, check its current state.
        if status == "available":
            if equipment["status"] != "maintenance":
                raise EquipmentError(
                    "Only equipment under repair can be released from repair."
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

        # Save the new status in the database.
        connection.execute(
            "UPDATE equipment SET status = ? WHERE id = ?",
            (status, equipment_id),
        )

        # Read back the updated equipment.
        saved = get_record(connection, "equipment", equipment_id)

    # Leaving the transaction successfully commits the change.
    return saved
