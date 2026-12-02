const WORD_RE = /[A-Za-z]+/g;
const LETTER_RE = /[A-Za-z]/g;
const VOWELS = new Set("AEIOUaeiou");
const encoder = new TextEncoder();


function words(sentence) {
  return sentence.match(WORD_RE) ?? [];
}


function letters(sentence) {
  return sentence.match(LETTER_RE) ?? [];
}


function compactJson(value) {
  return JSON.stringify(value);
}


function rot13(sentence) {
  return sentence.replace(/[A-Za-z]/g, (character) => {
    const base = character <= "Z" ? 65 : 97;
    return String.fromCharCode(base + ((character.charCodeAt(0) - base + 13) % 26));
  });
}


function base64Ascii(sentence) {
  return btoa(sentence);
}


const CRC_TABLE = new Uint32Array(256);
for (let value = 0; value < 256; value += 1) {
  let current = value;
  for (let bit = 0; bit < 8; bit += 1) {
    current = (current & 1) ? (0xEDB88320 ^ (current >>> 1)) : (current >>> 1);
  }
  CRC_TABLE[value] = current >>> 0;
}


function crc32(sentence) {
  let value = 0xFFFFFFFF;
  for (const byte of encoder.encode(sentence)) {
    value = CRC_TABLE[(value ^ byte) & 0xFF] ^ (value >>> 8);
  }
  return ((value ^ 0xFFFFFFFF) >>> 0).toString(16).toUpperCase().padStart(8, "0");
}


async function sha256(sentence) {
  const digest = await crypto.subtle.digest("SHA-256", encoder.encode(sentence));
  return [...new Uint8Array(digest)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}


function replaceWords(sentence, converter) {
  return sentence.replace(/[A-Za-z]+/g, converter);
}


function ngrams(values, width) {
  const result = [];
  for (let index = 0; index <= values.length - width; index += 1) {
    result.push(values.slice(index, index + width).join(" "));
  }
  return result;
}


function levenshtein(left, right) {
  let previous = Array.from({ length: right.length + 1 }, (_, index) => index);
  for (let leftIndex = 1; leftIndex <= left.length; leftIndex += 1) {
    const current = [leftIndex];
    for (let rightIndex = 1; rightIndex <= right.length; rightIndex += 1) {
      current.push(Math.min(
        current[current.length - 1] + 1,
        previous[rightIndex] + 1,
        previous[rightIndex - 1] + (left[leftIndex - 1] === right[rightIndex - 1] ? 0 : 1),
      ));
    }
    previous = current;
  }
  return previous.at(-1);
}


export function validateSentence(sentence) {
  const errors = [];
  if (typeof sentence !== "string") {
    return { valid: false, errors: ["Sentence must be text."], byteLength: 0, repeatedWord: null };
  }
  if (sentence.includes("\n") || sentence.includes("\r")) {
    errors.push("Sentence must stay on one line.");
  }
  const bytes = encoder.encode(sentence);
  if (bytes.length < 6 || bytes.length > 280) {
    errors.push("Sentence must contain 6–280 bytes.");
  }
  if ([...bytes].some((byte) => byte < 0x20 || byte > 0x7E)) {
    errors.push("Sentence must contain printable ASCII only.");
  }
  const normalizedWords = words(sentence).map((word) => word.toLowerCase());
  if (normalizedWords.length < 6) {
    errors.push("Sentence must contain at least six words.");
  }
  const counts = new Map();
  for (const word of normalizedWords) counts.set(word, (counts.get(word) ?? 0) + 1);
  const repeated = [...counts].filter(([, count]) => count > 1).map(([word]) => word);
  if (repeated.length !== 1) {
    errors.push("Sentence must contain exactly one repeated word.");
  }
  return {
    valid: errors.length === 0,
    errors,
    byteLength: bytes.length,
    repeatedWord: repeated.length === 1 ? repeated[0] : null,
  };
}


export async function computeVoices(sentence) {
  const validation = validateSentence(sentence);
  if (!validation.valid) throw new RangeError(validation.errors.join(" "));

  const sourceWords = words(sentence);
  const normalizedWords = sourceWords.map((word) => word.toLowerCase());
  const sourceLetters = letters(sentence);
  const normalizedLetters = sourceLetters.map((letter) => letter.toLowerCase()).join("");
  const bytes = encoder.encode(sentence);
  const repeatedWord = validation.repeatedWord;
  const repeatedIndexes = normalizedWords
    .map((word, index) => (word === repeatedWord ? index + 1 : null))
    .filter((value) => value !== null);
  const compressed = sentence.replaceAll(" ", "");
  const uniqueLetters = [];
  for (const letter of sourceLetters.map((value) => value.toLowerCase())) {
    if (!uniqueLetters.includes(letter)) uniqueLetters.push(letter);
  }
  const longest = sourceWords.reduce(
    (winner, candidate) => (candidate.length > winner.length ? candidate : winner),
    "",
  );
  const leet = sentence.replace(/[AEIOSTaeiost]/g, (character) => ({
    a: "4", e: "3", i: "1", o: "0", s: "5", t: "7",
  })[character.toLowerCase()]);
  const vowels = sourceLetters.filter((letter) => VOWELS.has(letter)).length;
  const total = [...bytes].reduce((sum, byte) => sum + byte, 0);
  const sha = await sha256(sentence);

  const payloads = [
    sentence,
    sentence.toUpperCase(),
    sentence.toLowerCase(),
    [...sentence].reverse().join(""),
    rot13(sentence),
    base64Ascii(sentence),
    [...sentence].filter((character) => VOWELS.has(character)).join("").toLowerCase(),
    [...sentence].filter((character) => !VOWELS.has(character)).join(""),
    `ASCII_SUM=${total}; MOD1024=${total % 1024}`,
    `CRC32(${crc32(sentence)})`,
    `SHA256(${sha})`,
    `WORDS=${sourceWords.length}`,
    `CHARS_TOTAL=${bytes.length}; CHARS_NO_SPACE=${encoder.encode(compressed).length}`,
    `BYTES_UTF8=${bytes.length}`,
    `LETTERS=${sourceLetters.length}; VOWELS=${vowels}; CONSONANTS=${sourceLetters.length - vowels}`,
    compactJson({ compressed, length: encoder.encode(compressed).length }),
    `WORD_LENGTHS=${sourceWords.map((word) => word.length).join(",")}`,
    `UNIQUE_LETTERS=${uniqueLetters.join("")}`,
    `SORTED_UNIQUE_LETTERS=${[...new Set(sourceLetters.map((letter) => letter.toLowerCase()))].sort().join("")}`,
    `DIGITS=${[...sentence].filter((character) => /[0-9]/.test(character)).length}; PUNCT=${[...sentence].filter((character) => !/[A-Za-z0-9 ]/.test(character)).length}`,
    `WORDS_REVERSED -> ${[...normalizedWords].reverse().join(" ")}`,
    `TITLECASE -> ${replaceWords(sentence, (word) => word[0].toUpperCase() + word.slice(1).toLowerCase())}`,
    `ALTERNATING -> ${replaceWords(sentence, (word) => [...word].map((character, index) => (index % 2 === 0 ? character.toLowerCase() : character.toUpperCase())).join(""))}`,
    `LEET -> ${leet}`,
    `CONSONANTS -> ${sourceLetters.filter((letter) => !VOWELS.has(letter)).join("")}`,
    `BIGRAMS -> ${ngrams(normalizedWords, 2).join(" | ")}`,
    `TRIGRAMS -> ${ngrams(normalizedWords, 3).join(" | ")}`,
    compactJson({ word: repeatedWord, indexes: repeatedIndexes }),
    `PALINDROME=${normalizedLetters === [...normalizedLetters].reverse().join("") ? "TRUE" : "FALSE"}`,
    compactJson({
      head: `${normalizedWords[0]} ${normalizedWords[1]}`,
      pivot: normalizedWords[3],
      tail: [normalizedWords[5], normalizedWords.at(-1)],
    }),
    `LONGEST_WORD=${longest.toLowerCase()}; LENGTH=${longest.length}`,
    `LEVENSHTEIN(LETTERS,REVERSED)=${levenshtein(normalizedLetters, [...normalizedLetters].reverse().join(""))}`,
    "VERIFIED::RULES=33::COMPLETE",
  ];
  return payloads.map((payload, index) => `VOICE_${String(index + 1).padStart(2, "0")}:: ${payload}`);
}
