using System.Buffers.Binary;
using System.Security.Cryptography;

namespace ShadowverseFan.DeckSearch.V8;

internal static class V8Seeds
{
    // HashCode.Combine is process-salted; derive non-zero, domain-separated replay seeds.
    public static int Mix(params int[] parts)
    {
        byte[] buf = new byte[4 * parts.Length];
        for (int i = 0; i < parts.Length; i++) BinaryPrimitives.WriteInt32LittleEndian(buf.AsSpan(4 * i), parts[i]);
        int seed = BinaryPrimitives.ReadInt32LittleEndian(SHA256.HashData(buf)) & int.MaxValue;
        return seed == 0 ? 1 : seed;
    }
}
