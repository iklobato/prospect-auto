import random
from collections import Counter, defaultdict

corpus = [["the", "cat", "sat", "on", "the", "mat"], ["the", "dog", "ran", "in", "the", "park"], ["the", "cat", "ran", "quickly"]]


class BigramPredictor:
    def __init__(self, corpus):
        print("🔍 Initializing BigramPredictor...")
        self.corpus = corpus
        self.count = defaultdict(Counter)
        self.calculate()
        print("✅ Initialization complete.\n")

    def calculate(self):
        print("📊 Calculating bigram frequencies...")
        for idx, sentence in enumerate(self.corpus):
            print(f"\n🧩 Processing sentence {idx + 1}: {' '.join(sentence)}")
            for i in range(len(sentence) - 1):
                first, second = sentence[i], sentence[i + 1]
                self.count[first][second] += 1
                print(f"   ➕ Added bigram ('{first}', '{second}') → count = {self.count[first][second]}")
        print("\n✅ Bigram frequency calculation complete.")
        print("📘 Final bigram count dictionary:")
        for word, next_words in self.count.items():
            print(f"   '{word}': {dict(next_words)}")
        print()

    def predict(self, word):
        print(f"🔮 Predicting most likely next word for: '{word}'")
        if word not in self.count or not self.count[word]:
            print("⚠️  No next word found in corpus for this word.")
            return None
        next_word, freq = self.count[word].most_common(1)[0]
        print(f"✅ Most likely next word: '{next_word}' (count = {freq})\n")
        return next_word

    def random_next(self, word):
        print(f"🎲 Randomly choosing next word for: '{word}' (weighted by frequency)")
        if word not in self.count or not self.count[word]:
            print("⚠️  No next word found in corpus for this word.")
            return None
        choices, weights = zip(*self.count[word].items())
        next_word = random.choices(choices, weights=weights, k=1)[0]
        print(f"✅ Randomly selected: '{next_word}' (choices = {choices}, weights = {weights})\n")
        return next_word


# Example usage:
predictor = BigramPredictor(corpus)

print("🔍 Testing deterministic prediction:")
predictor.predict("the")

print("🎲 Testing random weighted prediction:")
predictor.random_next("the")
