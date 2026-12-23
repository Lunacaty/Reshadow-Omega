using System;
using System.IO;
using ShadowverseFan.DeckSearch.V9;

namespace ShadowverseFan.DeckSearch.V10;

/// <summary>
/// Lossless transport of the producer's role-authorized V9 packet, not a claim
/// that V9 exposes every game mechanic. Array rows are ragged; V9 row ordering,
/// references, rule sentinels, event timing features and material CSR are unchanged.
/// </summary>
internal sealed class V10FullObservation
{
    internal const uint WireMagic = 0x4F303156; // ASCII V10O
    internal const int WireVersion = 1;
    internal V9EncodedObservation Role { get; }
    // Parallel to rows selected by OwnHandRows; -1 means not observed.
    internal int[] OwnHandRows { get; }
    internal int[] OwnHandHeldTurns { get; }

    private V10FullObservation(V9EncodedObservation role, int[] rows, int[] age)
        => (Role, OwnHandRows, OwnHandHeldTurns) = (role, rows, age);

    internal static V10FullObservation Capture(V9EncodedObservation role, ReadOnlySpan<int> heldTurns = default)
    {
        ArgumentNullException.ThrowIfNull(role);
        Validate(role);
        int handCount = 0;
        for (int i = 0; i < role.EntityCount; i++) if (OwnHand(role, i)) handCount++;
        if (!heldTurns.IsEmpty && heldTurns.Length != handCount)
            throw new ArgumentException("Age must align with all own-hand rows.", nameof(heldTurns));
        var rows = new int[handCount];
        var age = new int[handCount];
        for (int i = 0, row = 0; i < role.EntityCount; i++)
        {
            if (!OwnHand(role, i)) continue;
            rows[row] = i;
            age[row] = heldTurns.IsEmpty ? -1 : heldTurns[row];
            if (age[row] < -1) throw new ArgumentOutOfRangeException(nameof(heldTurns));
            row++;
        }

        // Freshly constructed V9EncodedObservation is already owned and never mutated after capture.
        return new V10FullObservation(role, rows, age);
    }

    private static bool OwnHand(V9EncodedObservation s, int row)
    {
        int o = row * V9ObservationEncoder.EntityDim;
        return s.EntityFeats[o] > 0f && s.EntityFeats[o + 7] > 0f;
    }

    internal static void Validate(V9EncodedObservation s)
    {
        int e = s.EntityCount, t = s.EventCount, a = s.ActionCount;
        if (e < 0 || t < 0 || a < 0 || s.GlobalVec.Length != V9ObservationEncoder.GlobalDim ||
            s.SummarySnapshot.Length != 16 ||
            s.EntityFeats.LongLength != (long)e * V9ObservationEncoder.EntityDim || s.EntityRules.Length != e ||
            s.EventFeats.LongLength != (long)t * V9ObservationEncoder.EventDim ||
            s.EventSubjectRules.Length != t || s.EventTargetRules.Length != t ||
            s.LegalFeats.LongLength != (long)a * V9ObservationEncoder.LegalDim ||
            s.SubjectIdx.Length != a || s.TargetIdx.Length != a || s.ActionRules.Length != a ||
            s.ProductRules.Length != a || s.MaterialPtr.LongLength != (long)a + 1 ||
            s.MaterialPtr[0] != 0 || s.MaterialPtr[^1] != s.MaterialIdx.Length)
            throw new InvalidDataException("V10 role packet shape/CSR mismatch.");
        for (int i = 1; i < s.MaterialPtr.Length; i++)
            if (s.MaterialPtr[i] < s.MaterialPtr[i - 1])
                throw new InvalidDataException("V10 material CSR pointers are not monotone.");
    }

    // Canonical little-endian bytes: magic/version, scalars, then length-prefixed
    // arrays in the order below. No half-precision conversion or padding.
    internal void WriteTo(BinaryWriter writer)
    {
        ArgumentNullException.ThrowIfNull(writer);
        var s = Role;
        Validate(s);
        writer.Write(WireMagic); writer.Write(WireVersion);
        writer.Write(s.Seat); writer.Write(s.TurnNumber); writer.Write(s.IsChoicePrompt);
        writer.Write(s.EntityCount); writer.Write(s.EventCount); writer.Write(s.ActionCount);
        Write(writer, s.GlobalVec); Write(writer, s.SummarySnapshot);
        Write(writer, s.EntityFeats); Write(writer, s.EntityRules);
        Write(writer, s.EventFeats); Write(writer, s.EventSubjectRules); Write(writer, s.EventTargetRules);
        Write(writer, s.LegalFeats); Write(writer, s.SubjectIdx); Write(writer, s.TargetIdx);
        Write(writer, s.ActionRules); Write(writer, s.ProductRules);
        Write(writer, s.MaterialPtr); Write(writer, s.MaterialIdx);
        Write(writer, OwnHandRows); Write(writer, OwnHandHeldTurns);
    }

    private static void Write(BinaryWriter w, int[] a)
    {
        w.Write(a.Length);
        if(BitConverter.IsLittleEndian) w.Write(System.Runtime.InteropServices.MemoryMarshal.AsBytes(a.AsSpan()));
        else foreach (int v in a) w.Write(v);
    }

    private static void Write(BinaryWriter w, float[] a)
    {
        w.Write(a.Length);
        if(BitConverter.IsLittleEndian) w.Write(System.Runtime.InteropServices.MemoryMarshal.AsBytes(a.AsSpan()));
        else foreach (float v in a) w.Write(BitConverter.SingleToInt32Bits(v));
    }
}
