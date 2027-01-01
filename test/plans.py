"""The whole plan of four made-up orders ("dor" = the long one, when its file is there): is everything in it, may only those in who should, and which rules does the database hold? What must be there stands here, he never sees it.

    .venv/bin/python test/plans.py [clinic school rental small dor] [show] [locks] [once] [once_aside] [fresh]        locks = instead 33 rules with known columns; once = what may be taken only once, out of 8 orders that don't say it (aside: 12, only the number)
"""
import os, re, sys, time; sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import kept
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

# What is taken, and is there only one of it? He was sure that "the same cake for the same day is never given to two people" (30 December 2026). () = nothing here is there only once
HOUR, DAYS, EVER = ("every hour",), ("days that overlap", "every day"), ("ever", "while it is open")
ONCE = [("a site for my uncle's bakery where people order a cake for a day and the baker sees the cakes of today", "", ()), ("a site for a tennis club where members log in and book a court", "court", HOUR),
        ("a site for a small hotel with eight rooms, guests book a room for some nights", "room", DAYS), ("a site for a dog school where owners sign a dog up for a course", "", ()), ("a website for a barber where people can book a haircut", "time|hour|slot|chair|barber", HOUR),
        ("a site for a food bank, a family picks a day to come and a helper ticks off who came", "", ()), ("a site for my flower shop, people order a bouquet and say when they fetch it", "", ()), ("a site for a small theatre where people reserve a seat for a show", "seat", (*EVER, "every day", "every hour"))]
ONCE_ASIDE = [("a site where people order my home made soap in boxes and I see what I have to send", "", ()), ("a site for swimming lessons, parents sign their child up for a group of ten", "", ()), ("a site for a tattoo artist, people book a time with her", "time|hour|slot|artist", HOUR),
              ("a site for my paintings, people look at them and reserve one", "painting", EVER), ("a site where neighbours rent my three trailers for some days", "trailer", DAYS), ("a site for a karaoke bar, groups book one of the four boxes for an hour", "box|cabin|room", HOUR),
              ("a site for a pizza place, people order pizza and the cook sees the open orders", "", ()), ("a site for a choir, singers say whether they come to the rehearsal", "", ()), ("a site for a student house where people book the washing machine", "machine|time|hour|slot", HOUR),
              ("a site for our holiday flat, people ask for their weeks", "flat|week|day|night|date", DAYS), ("a site for a guided walk through the old town, people sign up for a Sunday", "", ()), ("a site for renting wedding dresses, a bride takes one for her weekend", "dress", DAYS)]


def once(cases, aside):
    by, marks = {c[0]: c for c in cases}, {}

    def one(said):
        _, what, within = by[said]
        rules = [(r["rule"], r["within"]) for r in site._read(f"make {said}", None)[1] if r["within"] != "not that kind"]
        # a person who does something only once (signs up twice, says yes and no) is another matter, and fine
        rules = [(rule, w) for rule, w in rules if not re.search(r"^(?:a|an|the same|each|one|every|nobody|no) (?:\w+ )?(?:person|visitor|member|singer|family|dog|child|owner|parent|customer|guest)s?\b", rule, re.I)]
        if not (fine := not rules if not what else any(re.search(what, rule, re.I) and w in within for rule, w in rules)) and not aside:
            print(f"  WRONG {said}: {rules or 'no rule'}", flush=True)
        return "right" if fine else "missed"
    for said in by:
        marks[said] = (one(said), by[said])
    kept.result("once" + "_aside" * aside, marks, len(cases), again=one)


def locks():
    marks, found = {}, []
    for n in range(0, len(RULES), 6):  # as many as a real site has
        some = RULES[n:n + 6]
        got = {"things": [{"table": t, "fields": f.split()} for t, f in TABLES.items()], "rules": [{"say": say, "table": t, "held": "data"} for t, say, _, _ in some]}
        site._lock(got, [{"within": within} for _, _, within, _ in some], None)
        found += got["rules"]
    for (table, say, _, want), rule in zip(RULES, found):
        fine = (set(rule["once"]) == set(want.split()) or say == "Numbers start again at 1 every day" and set(rule["once"]) == {"line_id", "number", "day"})
        marks[f"{table}: {say}"] = ("right" if fine else "missed", want)
        if not fine:
            print(f"  {'TOO STRONG' if rule['once'] and (not want or set(rule['once']) < set(want.split())) else 'too weak'}: {say} -> {rule['once']}")
    kept.result("locks", marks, len(RULES))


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
    kept.remember(sys.argv)
    if "locks" in sys.argv:
        sys.exit(locks())
    if some := [a for a in sys.argv[1:] if a in ("once", "once_aside")]:
        sys.exit([once(ONCE_ASIDE if a.endswith("aside") else ONCE, a.endswith("aside")) for a in some] and None)
    for name in [a for a in sys.argv[1:] if a in SPECS or a == "dor" and os.path.exists(ORDER)] or list(SPECS):
        kept.seconds(0)
        said, must = SPECS[name] if name in SPECS else ("Build this project from its cahier des charges. Now only the front end, with mocked data and no database.\n\n" + open(ORDER, encoding="utf-8").read(), DOR)
        began = time.time()
        p = site.plan(said)
        print(f"{name}: {len(p['pages'])} pages, {(took := kept.seconds(began)):.0f} s, parts {p['parts']}, locks {[r['once'] for r in p['rules'] if r['once']]}", *(judged(name, must, p) or ["nothing wrong"]), sep="\n   ", flush=True)
        if name in SPECS:
            kept.result("plans", {name: ("missed" if judged(name, must, p) else "right", [*SPECS[name], WHO[name], LOCK[name]])}, len(SPECS), [took], lambda _, said=said, must=must, name=name: "missed" if judged(name, must, site.plan(said)) else "right")
        if "show" in sys.argv:
            for x in p["pages"]:
                print(f"   {x['path']} ({x['who']}) {x['does']}", *x["wishes"], sep="\n        ")
            for r in p["rules"]:
                print("   rule:", r["say"], r["table"], r["once"])
