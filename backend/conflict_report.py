"""Human-readable diagnostic labels; no database writes."""

def names(connection):
    return {table: dict(connection.execute('SELECT id,name FROM '+table))
            for table in ('teachers','classes','subjects','rooms')}


def entity(catalog, table, identifier):
    return catalog.get(table, {}).get(identifier, '#'+str(identifier))


def resource_label(catalog, slots, kind, identifier, slot_id):
    table, title = {'teacher_rules': ('teachers','giáo viên'),
                    'class_rules': ('classes','lớp'),
                    'room_rules': ('rooms','phòng')}[kind]
    slot = slots[slot_id]
    day = 'Chủ nhật' if slot['day']==8 else 'Thứ '+str(slot['day'])
    return f"Không trùng {title} {entity(catalog,table,identifier)} – {day}, {slot['session']}, tiết {slot['period']}"
