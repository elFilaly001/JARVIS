"""The whole plan of four made-up orders ("dor" = the long one, when its file is there): is everything in it, may only those in who should, and which rules does the database hold? What must be there stands here, he never sees it.

    .venv/bin/python test/plans.py [clinic school rental small dor] [show] [locks]        locks = instead 33 rules with known columns
"""
import os, re, sys, time; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from workshop import site
ORDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/state/challenge/cahier-des-charges.md"  # the long one: "dor"
DOR = dict(scan="waiting", take="ticket", told="almost|called", leave="leave", back="come back|again|find", walkin="no phone|walk", call="call", correct="correct", pause="pause", register="register", lines="limit", qr="print",
           employees=r"employees?[^.]{0,60}(?:deactiv|delet|add)|(?:add|manag|deactiv)\w*[^.]{0,30}employee", serves="serves|assign", link="choose a password|password", hours="opening hours", average="average")
SPECS = {
"clinic":("Build a site for my clinic, just the front end with mocked data. A patient books an appointment with a doctor on a free day and hour, sees his appointments, moves or cancels one, and downloads his prescriptions. A doctor sees the appointments of today, writes a note about a visit, writes a prescription, and says when he is on holiday. The owner adds doctors, changes them and removes them, sets the opening hours, sets the price of each kind of visit, sees how many visits there were each month and how many were cancelled, and answers messages from the contact form. One doctor never has two patients at the same hour of the same day. A patient has only one open appointment a day.",
  dict(book="book",move="move|cancel|reschedul",download="prescription",today="today",note="note",holiday="holiday|vacation|absence",doctors=r"(?:add|manage|creat)\w*[^.]{0,40}doctor",hours="opening hours",prices="price",stats="month",messages="message|contact")),
"school":("I need a tool for my language school with fake data. Students see their timetable, their homework, hand in homework as a file and see their marks. Teachers mark homework, write who was missing in a lesson, and upload lesson papers. The secretary signs up new students, puts them into groups, moves a lesson to another room, prints certificates, and notes who has paid. The director sees how many students each group has, which teachers gave how many lessons, and who has not paid yet. A room holds one lesson at a time.",
  dict(timetable="timetable|schedule",hand="hand in|submit",marks="mark|grade",missing="missing|absen|attendance",papers="paper|material|upload",signup="sign|enrol|new student",groups="group",room="room",certificates="certificate",paid="paid|payment",lessons="lessons")),
"rental":("Make a website for a car rental, front end only with mocked data. Visitors search the cars for some days, see photos of each car, compare two cars, reserve one, and find their reservation again with a code. The staff hands a car over and takes it back, writes down damage with photos, and marks a car as in repair. The owner adds and removes cars, sets prices for the summer and the winter, blocks a customer, and sees which cars earn the most each month.",
  dict(search="search",photos="photo",compare="compar",reserve="reserv",code="code",hand="hand",damage="damage",repair="repair",cars=r"(?:add|remov|manag)\w*[^.]{0,30}cars?",prices="price|season|summer",block="block",earn="earn|revenue|income")),
"small":("make a website for a barber where people can book a haircut",dict(book="book"))}
# Who may open the page where this is done, and the columns that may be there only once together (() = the coder tests the rule)
WHO = {"clinic": {r"writes? a note": "staff", r"adds? doctor": "admin", r"downloads?": "account"}, "school": {r"marks? homework": "staff", r"who has paid": "staff", r"see their marks": "account", r"has not paid": "admin"},
       "rental": {r"hands? a car|hands? over": "staff", r"blocks? a": "admin", r"compares?|with a code": "everyone"}, "small": {r"^(?!owner|admin|barber).*book a": "everyone", r"see ": "admin"}, "dor": {r"call the next": "staff", r"take a ticket": "everyone", r"add employees": "admin"}}
LOCK = {"clinic": [("doctor", 3)], "school": [("room", 3)], "rental": [], "small": [("time|slot|hour", 2)], "dor": [("number|code", 3)]}  # what one lock is about, and how many columns it has at least
TABLES = {"tickets": "line_id number guest_name guest_phone status created_at", "lines": "business_id name short_code qr_code_url is_paused", "bookings": "haircut_id date time_slot customer_name", "lessons": "group_id room_id teacher_id day_of_week start_time",
          "votes": "photo_id member_id created_at", "members": "name email", "shifts": "employee_id day start_time end_time", "checkins": "member_id created_at", "seats": "show_id seat buyer_email status", "reservations": "table_id date guest_name people",
          "courts": "court_id member_id date start_time players", "scores": "quiz_id student_id points day", "rounds": "nurse_id ward_id date time_slot notes", "coupons": "coupon_code shop_id percent", "reviews": "product_id account_id stars created_at",
          "appointments": "account_id doctor_id date time visit_type status", "classes": "group_id teacher_id room day start_time end_time", "bikes_out": "account_id bike_id date hour", "consultations": "patient_id lawyer_id day time_slot topic",
          "fines": "account_id amount reason paid day", "loans": "book_id account_id day returned_at"}
RULES = [("bookings", "The same time slot is never given to two people", "every hour", "date time_slot"), ("tickets", "Two guests never get the same number in the same line on the same day", "every day", "line_id number day"), ("tickets", "The same ticket is never given to two guests", "ever", ""),
         ("lessons", "A room holds one lesson at a time", "every hour", "room_id day_of_week start_time"), ("votes", "Everybody votes once for a photo", "ever", "photo_id member_id"), ("members", "Two members never have the same email", "ever", "email"), ("shifts", "An employee has one shift a day", "every day", "employee_id day"),
         ("checkins", "A member checks in once a day", "every day", "member_id day"), ("seats", "A seat is sold only once for a show", "ever", "show_id seat"), ("reservations", "A table is given away once an evening", "every day", "table_id date"), ("lines", "Two lines of a business never have the same short code", "ever", "business_id short_code"),
         ("courts", "A court can't be taken by two groups at once", "every hour", "court_id date start_time"), ("scores", "Each student does a quiz once per day", "every day", "quiz_id student_id day"), ("rounds", "A nurse can't be in two wards in the same hour", "every hour", "nurse_id date time_slot"),
         ("coupons", "The same code doesn't exist twice in one shop", "ever", "coupon_code shop_id"), ("reviews", "One review per customer for a product", "ever", "product_id account_id"),
         ("appointments", "One doctor never has two patients at the same hour of the same day", "every hour", "doctor_id date time"), ("appointments", "The same appointment is never given to two patients", "every hour", "doctor_id date time"),
         ("classes", "When a room is booked for a class, the same room is never given to two classes at the same time", "every hour", "room day start_time"), ("bikes_out", "The same bike is never given to two people in the same hour", "every hour", "bike_id date hour"),
         ("consultations", "A lawyer never sees two clients at once", "every hour", "lawyer_id day time_slot"),
         # from here on no two rows break the rule: they are here by mistake
         ("fines", "Fines are never removed", "ever", ""), ("lines", "The QR code of a line never changes", "ever", ""), ("tickets", "The guest who came first is called first", "ever", ""), ("tickets", "Two employees who press 'call next' at the same moment never get the same guest", "ever", ""),
         ("lines", "A paused line gives no new tickets", "ever", ""), ("tickets", "When the daily limit is reached nobody can take a ticket until the next day", "every day", ""), ("tickets", "Numbers start again at 1 every day", "every day", ""), ("tickets", "A ticket has the short code of its line and a number", "ever", ""),
         ("tickets", "Pressing twice gives one ticket", "ever", ""), ("loans", "A reader borrows at most five books", "ever", ""), ("bookings", "A booking can be moved until one hour before", "every hour", ""), ("tickets", "A guest has only one active ticket a day", "every day", "")]


def locks():
    good, found = 0, []
    for n in range(0, len(RULES), 6):  # as many as a real site has
        some = RULES[n:n + 6]
        got = {"things": [{"table": t, "fields": f.split()} for t, f in TABLES.items()], "rules": [{"say": say, "table": t, "held": "data"} for t, say, _, _ in some]}
        site._lock(got, [{"within": within} for _, _, within, _ in some], None)
        found += got["rules"]
    for (table, say, _, want), rule in zip(RULES, found):
        good += (fine := set(rule["once"]) == set(want.split()) or say == "Numbers start again at 1 every day" and set(rule["once"]) == {"line_id", "number", "day"})
        if not fine:
            print(f"  {'TOO STRONG' if rule['once'] and (not want or set(rule['once']) < set(want.split())) else 'too weak'}: {say} -> {rule['once']}")
    print(f"locks: {good} of {len(RULES)}")


def judged(name, must, p):
    """Everything that is wrong with a plan, in words."""
    pages = [(x, " ".join([x["path"], x["does"], *x.get("wishes", [])])) for x in p["pages"]]
    found = [f"{k} is on no page" for k, rx in must.items() if not any(re.search(rx, text, re.I) for _, text in pages)]
    for rx, who in WHO[name].items():
        found += [f"{x['path']} is for {x['who']}, not {who}: {rx}" for x, _ in pages if any(re.search(rx, w, re.I) for w in x.get("wishes", ())) and x["who"] != who]
    held = [r["once"] for r in p["rules"] if r["once"]]
    found += [f"no lock about {rx}" for rx, _ in LOCK[name] if not any(re.search(rx, " ".join(once)) for once in held)]
    found += [f"a lock that holds nothing, two people can still take the same: {r['once']} for {r['say']}" for r in p["rules"] if re.search(r"\btwo (?:people|patients|guests|visitors|customers|clients)\b", r["say"]) and any(re.search("account|patient|guest|visitor|customer|client", f) for f in r["once"])]
    found += [f"a lock that is too strong: {once}" for once in held for rx, least in LOCK[name] if re.search(rx, " ".join(once)) and len(once) < least]
    tables = {t["table"] for t in p["things"]}
    return found + [f"{x['path']} uses {t}, and there is no such table" for x in p["pages"] for t in x.get("uses", ()) if t not in tables and t != "accounts"]


if __name__ == "__main__":
    if "locks" in sys.argv:
        sys.exit(locks())
    for name in [a for a in sys.argv[1:] if a in SPECS or a == "dor" and os.path.exists(ORDER)] or list(SPECS):
        said, must = SPECS[name] if name in SPECS else ("Build this project from its cahier des charges. Now only the front end, with mocked data and no database.\n\n" + open(ORDER, encoding="utf-8").read(), DOR)
        began = time.time()
        p = site.plan(said)
        print(f"{name}: {len(p['pages'])} pages, {time.time() - began:.0f} s, parts {p['parts']}, locks {[r['once'] for r in p['rules'] if r['once']]}", *(judged(name, must, p) or ["nothing wrong"]), sep="\n   ", flush=True)
        if "show" in sys.argv:
            for x in p["pages"]:
                print(f"   {x['path']} ({x['who']}) {x['does']}", *x["wishes"], sep="\n        ")
            for r in p["rules"]:
                print("   rule:", r["say"], r["table"], r["once"])
