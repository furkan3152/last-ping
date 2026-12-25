// When the nights of a file begin and when they end. The same times stand in src/lastping/config.py.
export const HOUR = 36e5, DAY = 24 * HOUR;

// A lock counts from the next midnight UTC on. Until six hours after it the validators try to fetch the file, after that the lock is void for ever.
export const firstNight = at => Math.ceil(at / DAY) * DAY;
export const deadline = at => firstNight(at) + 6 * HOUR;

// A night is decided three days and six hours after its midnight. Five are needed, and by the next hour the result is public.
export const KNOWN = 78 * HOUR, NIGHTS = 5;
export const decided = at => firstNight(at) + (NIGHTS - 1) * DAY + KNOWN;
