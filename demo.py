import hashlib
import os


# TOY DEMO: Subliminal Channel in Exponential ElGamal
# and a Defense Inspired by Double-Splitting / PubRG


# Simulated ElGamal Parameters (toy values)
P = 88667
G = 70322
H = 12345   # Simulated election authority public key

# Simulated public blockchain beacon (fixed)
SIMULATED_BLOCK_HEIGHT = 842911
SIMULATED_BLOCK_HASH = "0000000000000000007f3c2a91b6d4e8c5f1a2b3c4d5e6f7890abc123456789"


# Helper functions


def hash_to_int(data_str: str) -> int:
    """Convert SHA-256 hash of a string into a large integer."""
    return int(hashlib.sha256(data_str.encode()).hexdigest(), 16)

def sample_nonzero_r(modulus: int) -> int:
    """
    Sample a nonzero value in {1, ..., modulus-1}.
    For this demo we use modulus = P-1.
    """
    return (int.from_bytes(os.urandom(4), 'big') % (modulus - 1)) + 1

def elgamal_encrypt_exponential(m: int, r: int):
    """
    Exponential ElGamal toy encryption:
        c1 = G^r mod P
        c2 = (G^m * H^r) mod P
    """
    c1 = pow(G, r, P)
    gm_mod_p = pow(G, m, P)
    hr_mod_p = pow(H, r, P)
    c2 = (gm_mod_p * hr_mod_p) % P
    return c1, c2, gm_mod_p, hr_mod_p

def attacker_decode_from_c1(c1: int) -> int:
    """
    Toy attacker rule:
    Read the last decimal digit of c1 as the leaked vote.
    This is intentionally simplistic for demonstration.
    """
    return int(str(c1)[-1])

def verify_commitment(seed_hex: str, published_commitment: str) -> bool:
    """Verify that the revealed seed matches the earlier commitment."""
    recomputed = hashlib.sha256(seed_hex.encode()).hexdigest()
    return recomputed == published_commitment

def derive_safe_r_from_seed_and_beacon(seed_hex: str, block_hash: str) -> int:
    """
    Derive final protected randomness from:
        safe_r = H(seed || block_hash) mod (P-1)
    mapped into {1, ..., P-2} to avoid r = 0.
    """
    raw = hash_to_int(seed_hex + block_hash) % (P - 1)
    if raw == 0:
        raw = 1
    return raw

def verify_protected_randomness(seed_hex: str, block_hash: str, claimed_r: int) -> bool:
    """Verifier recomputes safe_r from revealed seed and public beacon."""
    return derive_safe_r_from_seed_and_beacon(seed_hex, block_hash) == claimed_r


# Scenario 1: Subverted machine (subliminal leak)

def scenario_attack(voter_choice: int, verbose: bool = True):
    """
    Malicious machine rejection-samples r until the public c1 leaks the vote.
    """
    iterations = 0

    while True:
        iterations += 1
        malicious_r = sample_nonzero_r(P - 1)
        c1 = pow(G, malicious_r, P)

        # TOY BACKDOOR:
        # Keep sampling until the last digit of c1 matches the vote.
        if str(c1)[-1] == str(voter_choice):
            break

    c1, c2, gm_mod_p, hr_mod_p = elgamal_encrypt_exponential(voter_choice, malicious_r)
    decoded_vote = attacker_decode_from_c1(c1)

    if verbose:
        print("SCENARIO 1: Subverted Machine (No Defense)")
        print("  [NOTE] Toy subliminal channel: the machine biases randomness")
        print("         so the last digit of public c1 leaks the vote.\n")

        print(f"  [!] Found malicious r after {iterations} iterations.")
        print(f"  [>] MATH PROCESS:")
        print(f"      - Selected malicious_r: {malicious_r}")
        print(f"      - Compute c1 = G^r mod P = {G}^{malicious_r} mod {P} = {c1}")
        print(f"      - Compute G^m mod P = {G}^{voter_choice} mod {P} = {gm_mod_p}")
        print(f"      - Compute H^r mod P = {H}^{malicious_r} mod {P} = {hr_mod_p}")
        print(f"      - Compute c2 = (G^m * H^r) mod P = ({gm_mod_p} * {hr_mod_p}) mod {P} = {c2}")

        print(f"\n  [+] Machine outputs encrypted ballot: c1={c1}, c2={c2}")
        print(f"  [!] ATTACKER DECODES: last digit of c1 is '{str(c1)[-1]}',")
        print(f"      so the attacker guesses the vote is {decoded_vote}.")
        print()

    return {
        "iterations": iterations,
        "r": malicious_r,
        "c1": c1,
        "c2": c2,
        "decoded_vote": decoded_vote,
        "success": decoded_vote == voter_choice
    }


# Scenario 2: Defense inspired by double-splitting / PubRG

def scenario_defense(voter_choice: int, verbose: bool = True):
    """
    Improved toy defense:
    1. Machine chooses secret seed and publishes commitment
    2. Public beacon (simulated blockchain hash) arrives later
    3. Final randomness safe_r = H(seed || block_hash) mod (P-1)
    4. Verifier can recompute everything
    """

    # Step 1: machine chooses secret seed and commits BEFORE public randomness arrives
    seed_hex = os.urandom(16).hex()
    commitment = hashlib.sha256(seed_hex.encode()).hexdigest()

    # Step 2: public randomness (simulated blockchain beacon)
    block_height = SIMULATED_BLOCK_HEIGHT
    block_hash = SIMULATED_BLOCK_HASH

    # Step 3: derive protected randomness
    safe_r = derive_safe_r_from_seed_and_beacon(seed_hex, block_hash)

    # Step 4: encrypt vote using protected randomness
    safe_c1, safe_c2, gm_mod_p, safe_hr_mod_p = elgamal_encrypt_exponential(voter_choice, safe_r)

    # Step 5: verifier checks
    commitment_ok = verify_commitment(seed_hex, commitment)
    randomness_ok = verify_protected_randomness(seed_hex, block_hash, safe_r)

    # Attacker still tries the old decoding rule
    attacker_guess = attacker_decode_from_c1(safe_c1)

    if verbose:
        print("-" * 68)
        print("SCENARIO 2: Protected Machine (Defense Double-Splitting)")
        print("  [NOTE] Toy defense idea:")
        print("         - machine first commits to a secret seed")
        print("         - later a public beacon arrives")
        print("         - final randomness is derived from BOTH")
        print()

        print(f"  [*] Published commitment to secret seed: {commitment}")
        print(f"  [*] Public beacon:")
        print(f"      - Block height: {block_height}")
        print(f"      - Block hash:   {block_hash}")

        print(f"\n  [>] MATH PROCESS (Immunization):")
        print(f"      - safe_r = H(seed || block_hash) mod (P-1)")
        print(f"      - Derived safe_r = {safe_r}")

        print(f"\n  [>] MATH PROCESS (Encryption):")
        print(f"      - Compute c1 = G^safe_r mod P = {G}^{safe_r} mod {P} = {safe_c1}")
        print(f"      - Compute H^safe_r mod P = {H}^{safe_r} mod {P} = {safe_hr_mod_p}")
        print(f"      - Compute c2 = (G^m * H^safe_r) mod P = ({gm_mod_p} * {safe_hr_mod_p}) mod {P} = {safe_c2}")

        print(f"\n  [+] Machine outputs protected ballot: c1={safe_c1}, c2={safe_c2}")

        print(f"\n  [*] Machine reveals seed for verification: {seed_hex}")
        print(f"  [Verifier] Commitment valid? {commitment_ok}")
        print(f"  [Verifier] Recomputed safe_r valid? {randomness_ok}")

        if attacker_guess == voter_choice:
            print(f"\n  [-] ATTACKER'S OLD RULE GOT LUCKY THIS TIME.")
            print(f"      The last digit '{str(safe_c1)[-1]}' happened to match vote '{voter_choice}'.")
            print(f"      But the machine did NOT choose safe_r by rejection sampling.")
        else:
            print(f"\n  [+] DEFENSE SUCCESS:")
            print(f"      The attacker tried the old rule: last digit '{str(safe_c1)[-1]}'.")
            print(f"      That does NOT reveal the real vote '{voter_choice}'.")
            print(f"      The public beacon prevented the machine from biasing r in the old way.")
        print()

    return {
        "seed_hex": seed_hex,
        "commitment": commitment,
        "block_height": block_height,
        "block_hash": block_hash,
        "safe_r": safe_r,
        "c1": safe_c1,
        "c2": safe_c2,
        "attacker_guess": attacker_guess,
        "commitment_ok": commitment_ok,
        "randomness_ok": randomness_ok,
        "success": attacker_guess != voter_choice
    }



# Optional repeated experiment

def run_multiple_trials(voter_choice: int = 1, trials: int = 20):
    """
    Run repeated experiments to show:
    - attack mode leaks reliably
    - defense mode breaks the attacker's old decoding rule except by chance
    """
    attack_successes = 0
    defense_accidental_matches = 0

    total_attack_iterations = 0

    for _ in range(trials):
        attack_result = scenario_attack(voter_choice, verbose=False)
        defense_result = scenario_defense(voter_choice, verbose=False)

        if attack_result["success"]:
            attack_successes += 1

        if defense_result["attacker_guess"] == voter_choice:
            defense_accidental_matches += 1

        total_attack_iterations += attack_result["iterations"]

    avg_iterations = total_attack_iterations / trials

    print("=" * 68)
    print("SUMMARY OVER MULTIPLE TRIALS")
    print(f"  Trials run: {trials}")
    print(f"  Attack mode: attacker decoded correctly in {attack_successes}/{trials} trials")
    print(f"  Defense mode: attacker's old rule matched by chance in {defense_accidental_matches}/{trials} trials")
    print(f"  Average rejection-sampling effort in attack mode: {avg_iterations:.2f} iterations")
    print("=" * 68)
    print()



# Main

def simulate_evoting():
    print("TOY DEMO: Subliminal Channel in E-Voting and a Defense\n")

    voter_choice = 1  # secret vote
    print(f"[*] A citizen privately casts a vote: m = {voter_choice}\n")
    print("  Public Parameters:")
    print(f"  P (toy prime)            = {P}")
    print(f"  G (toy generator value)  = {G}")
    print(f"  H (authority public key) = {H}")
    print()

    # Single detailed attack demo
    scenario_attack(voter_choice, verbose=True)

    # Single detailed defense demo
    scenario_defense(voter_choice, verbose=True)

    # Repeated trials for stronger presentation
    run_multiple_trials(voter_choice=voter_choice, trials=20)


if __name__ == "__main__":
    simulate_evoting()
