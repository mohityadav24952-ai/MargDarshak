/** Explore India catalogue (D-033): 20 destinations for discovery only. No prices, ratings or availability.
 * Photos are Wikimedia Commons files under free licences, hot-linked at Commons' standard thumbnail widths
 * (500 and 960 px; other widths are refused). `plan` is the city the planner covers for that place: the place itself,
 * or the nearest covered city with its straight-line distance, which the planner states when it prefills it. */

export type DestinationCategory = "mountains" | "beaches" | "heritage" | "nature" | "spiritual";
export type PhotoCredit = { author: string; license: string; source: string };
export type Destination = {
  slug: string; name: string; region: string; line: string; categories: DestinationCategory[];
  photo: { src: string; srcSet: string; alt: string; credit: PhotoCredit };
  plan: { cityId: string; cityName: string; straightKm: number | null };
};

const C = (file: string) => {
  const b = `https://upload.wikimedia.org/wikipedia/commons/thumb/${file}`;
  const name = file.split("/").pop();
  return { src: `${b}/500px-${name}`, srcSet: `${b}/500px-${name} 500w, ${b}/960px-${name} 960w` };
};

export const CATEGORIES: { id: DestinationCategory; label: string }[] = [
  { id: "mountains", label: "Mountains" }, { id: "beaches", label: "Beaches" }, { id: "heritage", label: "Heritage" },
  { id: "nature", label: "Nature" }, { id: "spiritual", label: "Spiritual" },
];

export const DESTINATIONS: Destination[] = [
  { slug: "manali", name: "Manali", region: "Himachal Pradesh", line: "Mountain escapes and pine-scented mornings",
    categories: ["mountains"],
    photo: { ...C("0/03/Manali_City.jpg"), alt: "View of Manali",
      credit: {"author": "Neerajsinghazm", "license": "CC BY-SA 4.0", "source": "https://commons.wikimedia.org/wiki/File:Manali_City.jpg"} },
    plan: { cityId: "city:shimla", cityName: "Shimla", straightKm: 86 } },
  { slug: "shimla", name: "Shimla", region: "Himachal Pradesh", line: "Colonial lanes along a Himalayan ridge",
    categories: ["mountains", "heritage"],
    photo: { ...C("2/25/The_Ridge_Shimla_5.jpg"), alt: "The Ridge, Shimla",
      credit: {"author": "Virusism", "license": "CC BY-SA 4.0", "source": "https://commons.wikimedia.org/wiki/File:The_Ridge_Shimla_5.jpg"} },
    plan: { cityId: "city:shimla", cityName: "Shimla", straightKm: null } },
  { slug: "leh", name: "Leh", region: "Ladakh", line: "High desert, monasteries and clear skies",
    categories: ["mountains", "heritage"],
    photo: { ...C("3/36/Leh_Palace_2011.jpg"), alt: "Leh Palace, Leh",
      credit: {"author": "KennyOMG", "license": "CC BY-SA 4.0", "source": "https://commons.wikimedia.org/wiki/File:Leh_Palace_2011.jpg"} },
    plan: { cityId: "city:jammu", cityName: "Jammu", straightKm: 295 } },
  { slug: "srinagar", name: "Srinagar", region: "Jammu & Kashmir", line: "Shikaras on Dal Lake below snowy peaks",
    categories: ["mountains", "nature"],
    photo: { ...C("e/e1/Dal_Lake_Hazratbal_Srinagar.jpg"), alt: "Dal Lake, Srinagar",
      credit: {"author": "Suhail Skindar Sofi", "license": "CC BY-SA 4.0", "source": "https://commons.wikimedia.org/wiki/File:Dal_Lake_Hazratbal_Srinagar.jpg"} },
    plan: { cityId: "city:jammu", cityName: "Jammu", straightKm: 140 } },
  { slug: "rishikesh", name: "Rishikesh", region: "Uttarakhand", line: "River views, peaceful ghats and mountain air",
    categories: ["spiritual", "nature"],
    photo: { ...C("7/75/Rishikesh-Lakshman_Jhula_by_Kaustubh_Nayyar.jpg"), alt: "Lakshman Jhula, Rishikesh",
      credit: {"author": "KaustubhNayyar", "license": "CC BY-SA 4.0", "source": "https://commons.wikimedia.org/wiki/File:Rishikesh-Lakshman_Jhula_by_Kaustubh_Nayyar.jpg"} },
    plan: { cityId: "city:rishikesh", cityName: "Rishikesh", straightKm: null } },
  { slug: "nainital", name: "Nainital", region: "Uttarakhand", line: "A lake town ringed by green hills",
    categories: ["mountains", "nature"],
    photo: { ...C("2/28/The_Boat_and_The_Lake.jpg"), alt: "Naini Lake, Nainital",
      credit: {"author": "Incorelabs", "license": "CC BY-SA 4.0", "source": "https://commons.wikimedia.org/wiki/File:The_Boat_and_The_Lake.jpg"} },
    plan: { cityId: "city:moradabad", cityName: "Moradabad", straightKm: 90 } },
  { slug: "jaipur", name: "Jaipur", region: "Rajasthan", line: "The Pink City of palaces and bazaars",
    categories: ["heritage"],
    photo: { ...C("4/41/East_facade_Hawa_Mahal_Jaipur_from_ground_level_%28July_2022%29_-_img_01.jpg"), alt: "Hawa Mahal, Jaipur",
      credit: {"author": "Chainwit", "license": "CC BY-SA 4.0", "source": "https://commons.wikimedia.org/wiki/File:East_facade_Hawa_Mahal_Jaipur_from_ground_level_(July_2022)_-_img_01.jpg"} },
    plan: { cityId: "city:jaipur", cityName: "Jaipur", straightKm: null } },
  { slug: "udaipur", name: "Udaipur", region: "Rajasthan", line: "Palaces, lakes and timeless architecture",
    categories: ["heritage"],
    photo: { ...C("d/d2/Udaipur_Lake_India.JPG"), alt: "Lake Pichola, Udaipur",
      credit: {"author": "Uri Sittan Tripo", "license": "CC BY-SA 3.0", "source": "https://commons.wikimedia.org/wiki/File:Udaipur_Lake_India.JPG"} },
    plan: { cityId: "city:udaipur", cityName: "Udaipur", straightKm: null } },
  { slug: "jaisalmer", name: "Jaisalmer", region: "Rajasthan", line: "A golden fort rising from the Thar",
    categories: ["heritage"],
    photo: { ...C("4/47/Jaisalmer_forteresse.jpg"), alt: "Jaisalmer Fort, Jaisalmer",
      credit: {"author": "Gérard Janot", "license": "CC BY-SA 3.0", "source": "https://commons.wikimedia.org/wiki/File:Jaisalmer_forteresse.jpg"} },
    plan: { cityId: "city:jodhpur", cityName: "Jodhpur", straightKm: 222 } },
  { slug: "varanasi", name: "Varanasi", region: "Uttar Pradesh", line: "Ancient ghats on the Ganga",
    categories: ["spiritual", "heritage"],
    photo: { ...C("0/04/Ahilya_Ghat_by_the_Ganges%2C_Varanasi.jpg"), alt: "Ghats in Varanasi, Varanasi",
      credit: {"author": "Ken Wieland", "license": "CC BY-SA 2.0", "source": "https://commons.wikimedia.org/wiki/File:Ahilya_Ghat_by_the_Ganges,_Varanasi.jpg"} },
    plan: { cityId: "city:varanasi", cityName: "Varanasi", straightKm: null } },
  { slug: "agra", name: "Agra", region: "Uttar Pradesh", line: "Home of the Taj Mahal",
    categories: ["heritage"],
    photo: { ...C("1/1d/Taj_Mahal_%28Edited%29.jpeg"), alt: "Taj Mahal, Agra",
      credit: {"author": "Yann; edited by Jim Carter", "license": "CC BY-SA 4.0", "source": "https://commons.wikimedia.org/wiki/File:Taj_Mahal_(Edited).jpeg"} },
    plan: { cityId: "city:agra", cityName: "Agra", straightKm: null } },
  { slug: "rann-of-kutch", name: "Rann of Kutch", region: "Gujarat", line: "A white salt desert to the horizon",
    categories: ["nature"],
    photo: { ...C("b/b2/Rann_of_Kutch_-_White_Desert.jpg"), alt: "View of Rann of Kutch",
      credit: {"author": "Superfast1111", "license": "CC BY-SA 3.0", "source": "https://commons.wikimedia.org/wiki/File:Rann_of_Kutch_-_White_Desert.jpg"} },
    plan: { cityId: "city:ahmedabad", cityName: "Ahmedabad", straightKm: 297 } },
  { slug: "mumbai", name: "Mumbai", region: "Maharashtra", line: "The sea-facing city that never slows",
    categories: ["beaches", "heritage"],
    photo: { ...C("3/3a/Mumbai_03-2016_30_Gateway_of_India.jpg"), alt: "Gateway of India, Mumbai",
      credit: {"author": "A.Savin", "license": "FAL", "source": "https://commons.wikimedia.org/wiki/File:Mumbai_03-2016_30_Gateway_of_India.jpg"} },
    plan: { cityId: "city:mumbai", cityName: "Mumbai", straightKm: null } },
  { slug: "goa", name: "Goa", region: "Goa", line: "Palm-lined beaches and slow evenings",
    categories: ["beaches"],
    photo: { ...C("9/9c/Palolem_Beach%2C_South_Goa.jpg"), alt: "Palolem Beach, Goa",
      credit: {"author": "iMahesh", "license": "CC BY-SA 4.0", "source": "https://commons.wikimedia.org/wiki/File:Palolem_Beach,_South_Goa.jpg"} },
    plan: { cityId: "city:goa", cityName: "Goa", straightKm: null } },
  { slug: "hampi", name: "Hampi", region: "Karnataka", line: "Temple ruins among giant boulders",
    categories: ["heritage", "spiritual"],
    photo: { ...C("d/dd/Wide_angle_of_Galigopuram_of_Virupaksha_Temple%2C_Hampi_%2804%29_%28cropped%29.jpg"), alt: "View of Hampi",
      credit: {"author": "iMahesh", "license": "CC BY-SA 4.0", "source": "https://commons.wikimedia.org/wiki/File:Wide_angle_of_Galigopuram_of_Virupaksha_Temple,_Hampi_(04)_(cropped).jpg"} },
    plan: { cityId: "city:hubballi", cityName: "Hubballi", straightKm: 143 } },
  { slug: "bengaluru", name: "Bengaluru", region: "Karnataka", line: "Garden city, caf\u00e9s and grand civic buildings",
    categories: ["heritage"],
    photo: { ...C("c/ce/Lighting_of_Vidhana_Soudha.jpg"), alt: "Vidhana Soudha, Bengaluru",
      credit: {"author": "Yashaswi.jayakumar", "license": "CC BY-SA 4.0", "source": "https://commons.wikimedia.org/wiki/File:Lighting_of_Vidhana_Soudha.jpg"} },
    plan: { cityId: "city:bengaluru", cityName: "Bengaluru", straightKm: null } },
  { slug: "munnar", name: "Munnar", region: "Kerala", line: "Tea gardens among misty green hills",
    categories: ["mountains", "nature"],
    photo: { ...C("b/b9/Munnar_Overview.jpg"), alt: "View of Munnar",
      credit: {"author": "Kondephy", "license": "CC BY-SA 4.0", "source": "https://commons.wikimedia.org/wiki/File:Munnar_Overview.jpg"} },
    plan: { cityId: "city:kochi", cityName: "Kochi", straightKm: 89 } },
  { slug: "alleppey", name: "Alleppey", region: "Kerala", line: "Houseboats on quiet backwaters",
    categories: ["nature", "beaches"],
    photo: { ...C("e/ee/House_Boat_DSW.jpg"), alt: "Kerala backwaters, Alleppey",
      credit: {"author": "Augustus Binu", "license": "CC BY-SA 3.0", "source": "https://commons.wikimedia.org/wiki/File:House_Boat_DSW.jpg"} },
    plan: { cityId: "city:kochi", cityName: "Kochi", straightKm: 50 } },
  { slug: "ooty", name: "Ooty", region: "Tamil Nadu", line: "Nilgiri hills, lakes and eucalyptus air",
    categories: ["mountains", "nature"],
    photo: { ...C("c/c8/Ooty_Lake_in_Tamil_Nadu_04.jpg"), alt: "Ooty Lake, Ooty",
      credit: {"author": "Pinakpani", "license": "CC BY-SA 4.0", "source": "https://commons.wikimedia.org/wiki/File:Ooty_Lake_in_Tamil_Nadu_04.jpg"} },
    plan: { cityId: "city:coimbatore", cityName: "Coimbatore", straightKm: 52 } },
  { slug: "darjeeling", name: "Darjeeling", region: "West Bengal", line: "Tea estates and the toy train",
    categories: ["mountains", "heritage"],
    photo: { ...C("9/96/DarjeelingTrainFruitshop_%282%29.jpg"), alt: "View of Darjeeling",
      credit: {"author": "Arne Hückelheim", "license": "CC BY-SA 4.0", "source": "https://commons.wikimedia.org/wiki/File:DarjeelingTrainFruitshop_(2).jpg"} },
    plan: { cityId: "city:siliguri", cityName: "Siliguri", straightKm: 37 } },
];

/** Shown first on the home page. */
export const FEATURED = ["manali", "rishikesh", "udaipur", "munnar", "varanasi", "goa", "leh", "jaisalmer"];

export const destinationBySlug = (slug: string | null | undefined) => DESTINATIONS.find((d) => d.slug === slug) ?? null;

/** Page photos (same licence rules). */
export const HERO_PHOTO = {
  ...C("6/61/Nilgiri_Queen_Crosses_a_River_%2815408096996%29.jpg"),
  wide: "https://upload.wikimedia.org/wikipedia/commons/thumb/6/61/Nilgiri_Queen_Crosses_a_River_%2815408096996%29.jpg/1920px-Nilgiri_Queen_Crosses_a_River_%2815408096996%29.jpg",
  alt: "A blue mountain train crossing a stone-arched bridge over a river in forested hills",
  caption: "Nilgiri Mountain Railway, Tamil Nadu",
  credit: { author: "David Brossard", license: "CC BY-SA 2.0", source: "https://commons.wikimedia.org/wiki/File:Nilgiri_Queen_Crosses_a_River_(15408096996).jpg" } as PhotoCredit,
};
export const FORT_PHOTO = {
  ...C("9/99/Mehrangarh_Fort_sanhita.jpg"),
  alt: "Mehrangarh Fort above the blue city of Jodhpur",
  caption: "Mehrangarh Fort, Jodhpur",
  credit: {"author": "Sanhitasinha", "license": "CC BY-SA 4.0", "source": "https://commons.wikimedia.org/wiki/File:Mehrangarh_Fort_sanhita.jpg"} as PhotoCredit,
};

/** Short, general descriptions and well-known sights for the detail page. No timings, ticket prices or ratings. */
export const GUIDE: Record<string, { about: string; highlights: string[] }> = {
  manali: { about: "A hill town in the Kullu valley on the Beas river, ringed by Himalayan peaks and a starting point for the road to Lahaul and Ladakh.", highlights: ["Hadimba Devi Temple", "Old Manali", "Solang Valley", "Vashisht hot springs"] },
  shimla: { about: "Himachal Pradesh's capital, a former British summer capital spread along a ridge, reached by road or the Kalka–Shimla mountain railway.", highlights: ["The Ridge and Mall Road", "Christ Church", "Jakhoo Temple", "Kalka–Shimla Railway"] },
  leh: { about: "The main town of Ladakh, a high-altitude desert valley of monasteries and mountain passes. Give yourself time to acclimatise on arrival.", highlights: ["Leh Palace", "Shanti Stupa", "Thiksey Monastery", "Pangong Tso (day trip)"] },
  srinagar: { about: "The summer capital of Jammu & Kashmir, known for Dal Lake's houseboats and shikaras and its Mughal gardens.", highlights: ["Dal Lake", "Nishat Bagh", "Shalimar Bagh", "Hazratbal Shrine"] },
  rishikesh: { about: "A town on the Ganga at the foot of the Himalayas, known for its ashrams, yoga and the evening aarti on the ghats.", highlights: ["Lakshman Jhula", "Triveni Ghat aarti", "Parmarth Niketan", "River rafting stretches"] },
  nainital: { about: "A lake town in the Kumaon hills of Uttarakhand, built around the eye-shaped Naini Lake.", highlights: ["Naini Lake", "Naina Devi Temple", "Mall Road", "Snow View Point"] },
  jaipur: { about: "Rajasthan's capital, the Pink City, with forts, palaces and old bazaars laid out by Maharaja Jai Singh II.", highlights: ["Hawa Mahal", "Amber Fort", "City Palace", "Jantar Mantar"] },
  udaipur: { about: "The City of Lakes in southern Rajasthan, with palaces rising from Lake Pichola and the Aravalli hills around it.", highlights: ["City Palace", "Lake Pichola", "Jag Mandir", "Saheliyon-ki-Bari"] },
  jaisalmer: { about: "A desert city in the Thar, crowned by a living sandstone fort and carved havelis.", highlights: ["Jaisalmer Fort", "Patwon ki Haveli", "Gadisar Lake", "Sam sand dunes"] },
  varanasi: { about: "One of the world's oldest living cities, on the banks of the Ganga, known for its ghats and evening aarti.", highlights: ["Dashashwamedh Ghat aarti", "Kashi Vishwanath Temple", "Boat ride at dawn", "Sarnath (nearby)"] },
  agra: { about: "A Mughal-era city on the Yamuna, home of the Taj Mahal and Agra Fort.", highlights: ["Taj Mahal", "Agra Fort", "Itimad-ud-Daulah", "Fatehpur Sikri (nearby)"] },
  "rann-of-kutch": { about: "A vast seasonal salt marsh in Gujarat's Kutch district that turns into a white desert in the dry months.", highlights: ["White Rann near Dhordo", "Kalo Dungar", "Bhuj old city", "Kutch craft villages"] },
  mumbai: { about: "India's financial capital on the Arabian Sea, with colonial landmarks, sea-facing promenades and a famous food scene.", highlights: ["Gateway of India", "Marine Drive", "Chhatrapati Shivaji Maharaj Terminus", "Elephanta Caves"] },
  goa: { about: "India's smallest state, on the Konkan coast, known for its beaches, Portuguese-era churches and seafood.", highlights: ["Palolem Beach", "Basilica of Bom Jesus", "Fontainhas, Panaji", "Dudhsagar Falls"] },
  hampi: { about: "The ruins of Vijayanagara, a UNESCO World Heritage Site of temples and royal buildings among giant boulders.", highlights: ["Virupaksha Temple", "Vittala Temple stone chariot", "Lotus Mahal", "Matanga Hill"] },
  bengaluru: { about: "Karnataka's capital, a garden city of parks, cafés and grand civic buildings.", highlights: ["Vidhana Soudha", "Lalbagh Botanical Garden", "Cubbon Park", "Bangalore Palace"] },
  munnar: { about: "A hill station in Kerala's Western Ghats, covered in tea estates and misty valleys.", highlights: ["Tea gardens", "Eravikulam National Park", "Mattupetty Dam", "Top Station"] },
  alleppey: { about: "Alappuzha, a gateway to Kerala's backwaters, where houseboats drift along canals and lagoons.", highlights: ["Houseboat cruises", "Vembanad Lake", "Alappuzha Beach", "Kuttanad paddy fields"] },
  ooty: { about: "Udhagamandalam, a hill station in Tamil Nadu's Nilgiri hills, reached by road or the Nilgiri Mountain Railway.", highlights: ["Ooty Lake", "Government Botanical Garden", "Doddabetta Peak", "Nilgiri Mountain Railway"] },
  darjeeling: { about: "A Himalayan hill town in West Bengal, known for its tea estates, the toy train and views of Kangchenjunga.", highlights: ["Darjeeling Himalayan Railway", "Tiger Hill sunrise", "Batasia Loop", "Tea estates"] },
};

/** The photo of a covered city that is itself a catalogue destination, by city id or display name. Null when the
 * place has no photo of its own: callers show a plain panel, never another place's photo. */
export function photoForPlace(idOrName: string | null | undefined) {
  if (!idOrName) return null;
  const key = idOrName.trim().toLowerCase();
  const d = DESTINATIONS.find((x) => x.plan.straightKm === null
    && (x.plan.cityId === key || x.plan.cityName.toLowerCase() === key || `city:${x.slug}` === key));
  return d ? { ...d.photo, name: d.name, slug: d.slug } : null;
}

/** "Delhi → Lucknow" (or an old "city:delhi → city:lucknow") → "Lucknow". */
export const titleDestination = (title: string) => (title.split("→").pop() ?? "").trim().replace(/^city:/, "").replace(/-/g, " ");
