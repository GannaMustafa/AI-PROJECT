import data_loader
import random


rooms = data_loader.rooms
sessions = data_loader.sessions
time_slots = data_loader.time_slots

session_teacher_ids = sessions["teacher_id"].tolist()
session_course_ids = sessions["course_id"].tolist()
session_types = sessions["session_type"].tolist()
session_students = sessions["students"].tolist()
room_capacities = rooms["capacity"].tolist()
room_types = rooms["room_type"].tolist()


def make_table () :
    table = []
    for i in range(len(sessions)):
        slot = random.randint(0, len(time_slots) - 1)
        room = random.randint(0, len(rooms) - 1)
        table.append([
            slot,
            room
        ])

    return table

def copy_table(table):
    copied = []
    for i in table :
        row = []
        for j in i :
            row.append(j)
        copied.append(row)

    return copied


def check_constraints (table) :
    total = 0

    room_tracker = {}
    teacher_tracker = {}
    course_tracker = {}

    for i in range(len(table)):
        slot = table[i][0]
        room = table[i][1]
        teacher_id = session_teacher_ids[i]
        course_id = session_course_ids[i]
        session_type = session_types[i]

        room_key = (room, slot)
        room_tracker[room_key] = room_tracker.get(room_key, 0) + 1

        teacher_key = (teacher_id, slot) 
        teacher_tracker[teacher_key] = teacher_tracker.get(teacher_key, 0) + 1

        course_key = (course_id, slot)
        course_tracker[course_key] = course_tracker.get(course_key, 0 ) + 1

        capacity = room_capacities[room]
        students_num = session_students[i]

        if students_num > capacity :
            total += 1

        room_type = room_types[room]

        if session_type != room_type :
            total += 1

    for penalty in room_tracker.values():
        if penalty > 1 :
            total += (penalty - 1)

    for penalty in teacher_tracker.values():
            if penalty > 1 :
                total += (penalty - 1)

    for penalty in course_tracker.values():
            if penalty > 1 :
                total += (penalty - 1)

    return total