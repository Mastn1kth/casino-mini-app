import hashlib
import hmac


class ProvablyFair:
    @staticmethod
    def generate_result(server_seed: str, client_seed: str, nonce: int, max_value: int = 10_000_000) -> float:
        h = hmac.new(
            server_seed.encode(),
            f"{client_seed}-{nonce}".encode(),
            hashlib.sha512,
        ).hexdigest()
        lucky = int(h[0:13], 16)
        return (lucky % max_value) / max_value

    @staticmethod
    def hash_seed(seed: str) -> str:
        return hashlib.sha256(seed.encode()).hexdigest()

    @staticmethod
    def verify(server_seed: str, client_seed: str, nonce: int, expected_hash: str) -> bool:
        return ProvablyFair.hash_seed(server_seed) == expected_hash

    @staticmethod
    def crash_multiplier(server_seed: str, client_seed: str, nonce: int) -> float:
        h = hmac.new(
            server_seed.encode(),
            f"crash-{client_seed}-{nonce}".encode(),
            hashlib.sha512,
        ).hexdigest()
        lucky = int(h[0:13], 16)
        house_edge = 0.97
        result = house_edge / (1 - (lucky / 10_000_000))
        return max(1.00, round(result, 2))

    @staticmethod
    def dice_result(server_seed: str, client_seed: str, nonce: int) -> int:
        r = ProvablyFair.generate_result(server_seed, client_seed, nonce, 6)
        return int(r * 6) + 1

    @staticmethod
    def roulette_result(server_seed: str, client_seed: str, nonce: int) -> int:
        r = ProvablyFair.generate_result(server_seed, client_seed, nonce, 37)
        return int(r * 37)

    @staticmethod
    def coin_result(server_seed: str, client_seed: str, nonce: int) -> str:
        r = ProvablyFair.generate_result(server_seed, client_seed, nonce, 2)
        return "орел" if r < 0.5 else "решка"

    @staticmethod
    def mines_positions(server_seed: str, client_seed: str, nonce: int, mines: int) -> list[int]:
        positions = []
        used = set()
        i = 0
        while len(positions) < mines:
            salt = f"mines-{client_seed}-{nonce}-{i}"
            h = hmac.new(
                server_seed.encode(), salt.encode(), hashlib.sha512
            ).hexdigest()
            pos = int(h[0:13], 16) % 25
            if pos not in used:
                used.add(pos)
                positions.append(pos)
            i += 1
        return positions

    @staticmethod
    def slots_result(server_seed: str, client_seed: str, nonce: int) -> list[int]:
        symbols_count = 8
        reels = 5
        result = []
        for reel in range(reels):
            salt = f"slots-{client_seed}-{nonce}-{reel}"
            h = hmac.new(
                server_seed.encode(), salt.encode(), hashlib.sha512
            ).hexdigest()
            pos = int(h[0:13], 16) % symbols_count
            result.append(pos)
        return result
