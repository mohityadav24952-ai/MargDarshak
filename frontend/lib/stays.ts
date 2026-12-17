/** Stay helpers (D-035). Stays themselves are journey legs on the server (POST/PUT/DELETE /journeys/{id}/stays). */
export function addDays(d: string, n: number) {
  const x = new Date(`${d}T00:00:00Z`);
  x.setUTCDate(x.getUTCDate() + n);
  return x.toISOString().slice(0, 10);
}

/** External searches. Booking.com and Google Hotels take the city and dates in their public search URLs; the others open
 * the provider's own site to search there. None is an integration and none returns prices to MargDarshak. */
export function providerLinks(s: { cityName: string; checkIn: string; nights: number; guests: number; rooms: number }) {
  const out = addDays(s.checkIn, s.nights);
  const q = encodeURIComponent(s.cityName);
  return [
    { name: "Booking.com", prefilled: true,
      url: `https://www.booking.com/searchresults.html?ss=${q}&checkin=${s.checkIn}&checkout=${out}&group_adults=${s.guests}&no_rooms=${s.rooms}&group_children=0` },
    { name: "Google Hotels", prefilled: true,
      url: `https://www.google.com/travel/search?q=${encodeURIComponent(`hotels in ${s.cityName} ${s.checkIn} to ${out}`)}` },
    { name: "MakeMyTrip", prefilled: false, url: "https://www.makemytrip.com/hotels/" },
    { name: "Goibibo", prefilled: false, url: "https://www.goibibo.com/hotels/" },
    { name: "OYO", prefilled: false, url: "https://www.oyorooms.com/" },
    { name: "Agoda", prefilled: false, url: "https://www.agoda.com/" },
  ];
}
