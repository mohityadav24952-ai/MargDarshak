/** Rahii's occasional unprompted lines (D-038). Pure rules and original lines; no React, no clock.
 *
 * Rules (all must hold): speech on, Rahii shown, the tab visible, nobody typing, no bubble on screen, no dialog or
 * busy region open (booking, payment, confirmation), someone has touched the page recently, at least 4 minutes
 * since Rahii last spoke, and at most 2 unprompted lines on a page unless the user answers by tapping Rahii.
 * A line never repeats any of the last 5 shown. Lines never state prices, times, availability or booking status. */
import type { OutfitId } from "../character/wardrobe.ts";
import type { Rng } from "./rng.ts";

export type ChatterMood = "curious" | "excited" | "encouraging" | "sleepy" | "adventurous" | "celebratory" | "calm";

export const CHATTER = {
  minGapMs: 4 * 60_000,
  maxGapMs: 8 * 60_000,
  /** Unprompted lines allowed in a row while the user never taps Rahii back. */
  maxIgnored: 2,
  recentWindow: 5,
} as const;

export const MOOD_LINES: Record<ChatterMood, readonly string[]> = {
  curious: [
    "Somewhere new is calling!",
    "Mountains, beaches, or a little of both?",
    "I wonder what the chai tastes like there.",
    "Have you ever taken the slow train just for the view?",
    "Which window would you pick: hills or fields?",
    "Every map has a corner we have not looked at yet.",
    "What is the first thing you do when you reach a new city?",
    "I like guessing a town from its station sign.",
    "Morning departures or night journeys?",
    "A new place always smells a little different, doesn't it?",
    "Is there a city you keep saying you will visit someday?",
    "I wonder how many bridges lie between here and the sea.",
    "Which do you pack first: snacks or socks?",
    "Some places are best found by accident.",
    "Do you collect anything from your trips?",
    "Who would you take on your next journey?",
    "Old forts or quiet lakes?",
    "A local market tells you a lot about a place.",
    "I always look out for the first glimpse of the hills.",
    "Ever followed a river just to see where it goes?",
  ],
  excited: [
    "Destination found. Adventure pending!",
    "Ooh, this could be a lovely trip!",
    "My wings are already flapping!",
    "A new journey! My favourite kind of day.",
    "I packed my hat. Just in case.",
    "Let's make this one memorable!",
    "I can almost hear the station announcements.",
    "Tickets, snacks, window seat. Perfect.",
    "The best part? The journey is just beginning.",
    "Every great trip starts exactly like this.",
    "I love the moment a plan clicks into place.",
    "Hills ahead? Coast ahead? Either way, yay!",
    "My compass is spinning with joy.",
    "Ready when you are, traveller!",
    "This is the fun part: dreaming it up.",
    "A whole country to explore. Where first?",
    "I've got a good feeling about this one.",
    "Little bird, big plans!",
    "New roads make the best stories.",
    "Let's go see something wonderful.",
  ],
  encouraging: [
    "Take your time. Good journeys deserve good planning.",
    "Every great journey starts with one little plan.",
    "No rush. The mountains will wait.",
    "One step at a time gets you anywhere.",
    "Comparing options is part of the fun.",
    "A small change of plan can become a lovely memory.",
    "You're doing great. Keep going!",
    "Not sure yet? That's perfectly fine.",
    "Good planning now means calmer travel later.",
    "If something changes, we'll find another way.",
    "Check the details once more, then relax.",
    "A spare hour between connections is a kind gift to yourself.",
    "Every traveller started with a first trip.",
    "It's okay to take the scenic route.",
    "Little by little, the plan comes together.",
    "Trust your pace. It's your journey.",
    "You can always come back and tweak things.",
    "Plans are maps, not cages.",
    "Breathe. Sip water. Then pick a route.",
    "Whatever you choose, I'm right here.",
  ],
  sleepy: [
    "Mmm... five more minutes on the berth.",
    "Long journeys make for sleepy birds.",
    "I'll just rest my eyes. Wake me at the next station.",
    "The rocking of a train is the best lullaby.",
    "Yawn. Window seats are so cosy.",
    "Dreaming of tea at a hill station.",
    "My travel pillow and I are very good friends.",
    "Quiet carriage. Soft blanket. Bliss.",
    "Even explorers need a nap.",
    "Counting telegraph poles instead of sheep.",
    "Shh... the night train is humming.",
    "I'll be fresh as a morning breeze soon.",
    "A slow afternoon is a fine thing too.",
    "Sleepy wings, happy heart.",
    "Is it still night? Feels like night.",
    "The stars look lovely from a moving window.",
    "Rest now, wander later.",
    "Just a tiny travel snooze.",
    "Dreams are free tickets to anywhere.",
    "Zzz... still here, just resting.",
  ],
  adventurous: [
    "A little detour can become a lovely memory.",
    "Shall we try a route we've never taken?",
    "Two trains and a bus? Sounds like a story.",
    "The road less travelled has the best views.",
    "Pack light, wander far.",
    "Let's find where the map gets interesting.",
    "Every stop is a tiny adventure.",
    "Hills to climb, rivers to cross!",
    "My compass says: this way!",
    "Changing trains is just a mini adventure.",
    "New city, new street food, new memories.",
    "Who knows what's around the next bend?",
    "Explorers ask: what's beyond the last station?",
    "Brave little bird, big wide country.",
    "Let's go where the postcards come from.",
    "Sometimes the in-between is the best part.",
    "Footsteps fade, stories stay.",
    "Up the ghat road we go!",
    "A sunrise from a new place hits different.",
    "Adventure is just planning with a smile.",
  ],
  celebratory: [
    "Hooray! That's a journey well planned.",
    "Look at you, master trip planner!",
    "Time for a little happy dance.",
    "That calls for a celebration chai.",
    "Wings up! Well done!",
    "Another adventure in the books.",
    "Brilliant work, traveller!",
    "I'm so proud of us.",
    "You made that look easy.",
    "A happy trip deserves a happy hop.",
    "Every finished journey is a little victory.",
    "Confetti for you!",
    "That was a lovely one.",
    "Medals for the best travel buddy!",
    "Cheers to the road behind and the one ahead.",
    "What a journey!",
    "I'll remember this trip.",
    "Bravo! Where to next?",
    "The best kind of tired: travel tired.",
    "Celebrate the small wins too!",
  ],
  calm: [
    "The journey is the view.",
    "Slow travel is still travel.",
    "Watch the fields go by for a while.",
    "There's always time for chai.",
    "A good trip has room to breathe.",
    "The river doesn't hurry, and it still arrives.",
    "Let the landscape do the talking.",
    "Quiet moments make the best memories.",
    "Somewhere, a train is crossing a bridge right now.",
    "Sunsets look different from every window.",
    "Peaceful roads, gentle plans.",
    "Sometimes the best plan is a pause.",
    "Clouds over the hills. How lovely.",
    "Breathe in the mountain air, even from here.",
    "Small towns hold big stories.",
    "Rain on a window is its own kind of music.",
    "No hurry. Just the hum of the road.",
    "The world is wide and kind to the curious.",
    "Every station has its own rhythm.",
    "Rest is part of the journey too.",
  ],
};

export function moodForOutfit(o: OutfitId): ChatterMood {
  switch (o) {
    case "sleepy": return "sleepy";
    case "celebration": return "celebratory";
    case "adventure": case "mountain": return "adventurous";
    case "beach": case "rainy": return "calm";
    case "sky": case "train": return "excited";
    default: return "curious";
  }
}

export type ChatterState = {
  speechOn: boolean; shown: boolean; tabHidden: boolean; typing: boolean; hasBubble: boolean; blocked: boolean;
  /** No input for a long while: nobody is there. */
  idle: boolean;
  /** Unprompted lines shown since the user last tapped Rahii or changed page. */
  ignored: number;
};

export function canChatter(s: ChatterState): boolean {
  return s.speechOn && s.shown && !s.tabHidden && !s.typing && !s.hasBubble && !s.blocked && !s.idle && s.ignored < CHATTER.maxIgnored;
}

export function nextChatterAt(rng: Rng, from: number): number {
  return from + CHATTER.minGapMs + Math.floor(rng() * (CHATTER.maxGapMs - CHATTER.minGapMs));
}

/** A line from the mood's pool that is not among the last few shown. */
export function pickChatter(mood: ChatterMood, recent: readonly string[], rng: Rng): string {
  const pool = MOOD_LINES[mood];
  const fresh = pool.filter((l) => !recent.slice(-CHATTER.recentWindow).includes(l));
  const from = fresh.length ? fresh : pool;
  return from[Math.floor(rng() * from.length)] ?? pool[0]!;
}
