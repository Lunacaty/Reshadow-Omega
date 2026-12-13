def contrast(plain, supported, joint, volatility):
    return 0.45 * plain + 0.55 * supported + 0.15 * joint - 0.35 * volatility
