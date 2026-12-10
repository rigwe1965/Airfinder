"""The natural-language search must understand cities worldwide, in any order,
and never read an ordinary word as an airport code."""
from datetime import datetime

import pytest

from backend.services.ai_search import parse_natural_language as parse, understood_places

TODAY = datetime(2026, 12, 10)  # a Thursday


def p(query):
    return parse(query, _today=TODAY)


@pytest.mark.parametrize('query,origin,destination', [
    ('3 business class seats New York to London next Tuesday', 'JFK', 'LHR'),
    ('flight from Berlin to Barcelona', 'BER', 'BCN'),
    ('Frankfurt to Singapore', 'FRA', 'SIN'),
    ('to Tokyo from Paris', 'CDG', 'HND'),
    ('Dortmund - Palma', 'DTM', 'PMI'),
    ('Düsseldorf → Lisbon', 'DUS', 'LIS'),
    ('dusseldorf to sao paulo', 'DUS', 'GRU'),
    ('São Paulo to Madrid', 'GRU', 'MAD'),
    ('München to Wien', 'MUC', 'VIE'),
    ('NYC to Los Angeles', 'JFK', 'LAX'),
    ('cheap flight from Lagos to London next month', 'LOS', 'LHR'),
    ('Nairobi to Dubai', 'NBO', 'DXB'),
    ('MUC to JFK', 'MUC', 'JFK'),
    ('Sydney to Singapore in business', 'SYD', 'SIN'),
    ('London Heathrow to Hong Kong', 'LHR', 'HKG'),
    ('from new york city to mexico city', 'JFK', 'MEX'),
])
def test_routes_worldwide(query, origin, destination):
    r = p(query)
    assert (r['origin'], r['destination']) == (origin, destination)


def test_ordinary_words_are_not_airport_codes():
    # "NEW" was read as an airport in the old parser; "FOR", "THE" and "AND" are not airports either
    r = p('NEW flight FOR THE team AND me to London')
    assert r['origin'] is None and r['destination'] == 'LHR'


def test_lowercase_three_letters_are_not_codes():
    # only capitals count as a code; "jfk" is known as a name, "fra" is not
    r = p('fra to jfk')
    assert (r['origin'], r['destination']) == (None, 'JFK')


def test_one_place_only_is_reported():
    r = p('something to Berlin please')
    assert r['origin'] is None and r['destination'] == 'BER'
    assert understood_places('something to Berlin please') == ['Berlin']


def test_unknown_places():
    assert understood_places('from Atlantis to Narnia') == []


@pytest.mark.parametrize('query,n', [
    ('3 business class seats New York to London', 3),
    ('2 adults Berlin to Rome', 2),
    ('four people Paris to Madrid', 4),
    ('family of 5 Frankfurt to Dubai', 5),
    ('flight for 2 Munich to London', 2),
    ('Munich to London for 3 nights', 1),
    ('team of 12 London to Paris', 9),  # the most one booking takes
    ('London to Paris', 1),
])
def test_passengers(query, n):
    assert p(query)['passengers'] == n


@pytest.mark.parametrize('query,date', [
    ('London to Paris next Tuesday', '2026-12-15'),
    ('London to Paris on Thursday', '2026-12-17'),  # today is Thursday: the next one
    ('London to Paris tomorrow', '2026-12-11'),
    ('London to Paris on 14 March', '2027-03-14'),
    ('London to Paris March 14th', '2027-03-14'),
    ('London to Paris on 24.12.', '2026-12-24'),
    ('London to Paris 2027-01-05', '2027-01-05'),
    ('London to Paris next month', '2027-01-15'),
    ('London to Paris in February', '2027-02-15'),
    ('London to Paris in 3 weeks', '2026-12-31'),
    ('London to Paris next week', '2026-12-14'),
    ('London to Paris', '2026-12-24'),  # no date: in two weeks
    ('may I fly London to Paris', '2026-12-24'),  # "may" the verb is not May
])
def test_dates(query, date):
    assert p(query)['departure_date'] == date


def test_return_date_from_length_of_stay():
    r = p('Berlin to Lisbon on 14 March for a week')
    assert (r['departure_date'], r['return_date']) == ('2027-03-14', '2027-03-21')
    assert p('Berlin to Lisbon')['return_date'] is None


@pytest.mark.parametrize('query,cabin', [
    ('business class Frankfurt to Dubai', 'business'),
    ('premium economy London to New York', 'premium_economy'),
    ('first class Paris to Tokyo', 'first'),
    ('first week of March London to Paris', 'economy'),  # "first" alone is not a cabin
    ('London to Paris', 'economy'),
])
def test_cabin(query, cabin):
    assert p(query)['cabin'] == cabin


@pytest.mark.parametrize('query,budget', [
    ('London to Paris under €800', 800),
    ('London to Paris under 1.200 euros', 1200),
    ('London to Paris below $1,500', 1500),
    ('London to Paris max 2k', 2000),
    ('London to Paris', None),
])
def test_budget(query, budget):
    assert p(query)['budget_max_usd'] == budget


def test_api_finds_flights_for_a_european_query(client):
    resp = client.post('/api/flights/search/ai', json={'query': '2 seats Berlin to Barcelona on 14 March'})
    data = resp.get_json()
    assert resp.status_code == 200
    assert (data['parsed']['origin'], data['parsed']['destination'], data['parsed']['passengers']) == ('BER', 'BCN', 2)
    assert data['count'] > 0


def test_api_explains_what_is_missing(client):
    data = client.post('/api/flights/search/ai', json={'query': 'cheap flights to Berlin'}).get_json()
    assert data['results'] == []
    assert 'Berlin' in data['suggestion'] and 'Lagos' not in data['suggestion']


def test_featured_routes_span_the_world(client):
    routes = client.get('/api/flights/featured').get_json()['routes']
    from backend.services.mock_flights import AIRPORTS
    regions = {AIRPORTS[r['origin']]['region'] for r in routes} | {AIRPORTS[r['destination']]['region'] for r in routes}
    assert len(regions) >= 4
