from app.security.pii import scrub


def test_scrubs_contact_and_id_numbers():
    s = scrub(
        "Call me on +91 98765 43210 or 9876543210, mail a.b@example.com, PAN ABCDE1234F, aadhaar 2345 6789 0123"
    )
    assert "98765" not in s.text and "example.com" not in s.text and "ABCDE1234F" not in s.text
    assert "2345 6789 0123" not in s.text
    assert s.found["PHONE"] == 2 and s.found["EMAIL"] == 1 and s.found["ID_NUMBER"] == 2


def test_scrubs_self_introduced_and_known_names_but_keeps_places_and_trains():
    s = scrub(
        "Hi, my name is Rohan Mehta, travelling from Delhi on train 12017 with Priya", known_names=["Priya"]
    )
    assert "Rohan" not in s.text and "Priya" not in s.text
    assert "Delhi" in s.text and "12017" in s.text
    assert scrub("mera naam Ankit hai, kal Dehradun se Delhi").text.startswith("mera naam [NAME]")
    assert "Dehradun" in scrub("I am travelling to Dehradun").text  # "I am travelling" is not a name


def test_no_false_positive_on_dates_prices_and_pnr_like_numbers():
    s = scrub("Budget 8000, date 15/01/2027, PNR 4512345678? no wait, train 12345")
    assert "8000" in s.text and "15/01/2027" in s.text and "12345" in s.text
