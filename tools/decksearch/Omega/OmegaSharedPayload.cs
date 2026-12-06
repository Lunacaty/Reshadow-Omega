using System.Buffers;
using System.Buffers.Binary;
using System.IO.MemoryMappedFiles;
using System.Net.Sockets;
using System.Text;

namespace ShadowverseFan.DeckSearch.Omega;

// One reusable mapping per connection. TCP frames are doorbells and carry the request shape.
internal sealed class OmegaSharedPayload(MemoryMappedFile mapping, MemoryMappedViewAccessor view, string path,
    int capacity) : IDisposable
{
    private const int Magic = 0x4F4D5348;
    public int Capacity => capacity;
    internal byte[] Header { get; } = new byte[21];

    public static async Task<OmegaSharedPayload> OpenAsync(string directory, int capacity, NetworkStream stream,
        CancellationToken cancellation)
    {
        string name = Guid.NewGuid().ToString("N");
        string path = Path.Combine(directory, name + ".ipc");
        MemoryMappedFile mapping = null;
        MemoryMappedViewAccessor view = null;
        try
        {
            using var file = new FileStream(path, FileMode.CreateNew, FileAccess.ReadWrite, FileShare.ReadWrite | FileShare.Delete);
            file.SetLength(capacity);
            mapping = MemoryMappedFile.CreateFromFile(file, null, capacity, MemoryMappedFileAccess.ReadWrite,
                HandleInheritability.None, leaveOpen: true);
            view = mapping.CreateViewAccessor();
            byte[] hello = new byte[12 + 32];
            BinaryPrimitives.WriteInt32LittleEndian(hello, Magic);
            BinaryPrimitives.WriteInt32LittleEndian(hello.AsSpan(4), capacity);
            Encoding.ASCII.GetBytes(name, hello.AsSpan(12));
            await stream.WriteAsync(hello, cancellation).ConfigureAwait(false);
            await stream.ReadExactlyAsync(hello.AsMemory(0, 4), cancellation).ConfigureAwait(false);
            if (BinaryPrimitives.ReadInt32LittleEndian(hello) != Magic)
                throw new InvalidDataException("CUDA daemon rejected the shared payload mapping.");
            return new(mapping, view, path, capacity);
        }
        catch
        {
            stream.Dispose();
            view?.Dispose();
            mapping?.Dispose();
            TryDelete(path);
            throw;
        }
    }

    public unsafe void WriteRequest<TState>(int length, TState state, SpanAction<byte, TState> fill)
    {
        ValidateLength(length);
        byte* address = null;
        var handle = view.SafeMemoryMappedViewHandle;
        handle.AcquirePointer(ref address);
        try { fill(new Span<byte>(address + view.PointerOffset, length), state); }
        finally { handle.ReleasePointer(); }
    }

    public void WriteRequest(int length, SpanAction<byte, int> fill)
        => WriteRequest(length, length, fill);

    public async Task SignalAsync(NetworkStream stream, int headerLength, int responseLength, CancellationToken cancellation)
    {
        ValidateLength(responseLength);
        await stream.WriteAsync(Header.AsMemory(0, headerLength), cancellation).ConfigureAwait(false);
        await stream.ReadExactlyAsync(Header.AsMemory(0, 4), cancellation).ConfigureAwait(false);
        if (BinaryPrimitives.ReadInt32LittleEndian(Header) != responseLength)
            throw new InvalidDataException("CUDA shared payload response length mismatch.");
    }

    public delegate T ResponseReader<T>(ReadOnlySpan<byte> response);
    public delegate T ResponseReader<TState, T>(ReadOnlySpan<byte> response, TState state);

    public unsafe T ReadResponse<TState, T>(int length, TState state, ResponseReader<TState, T> read)
    {
        ValidateLength(length);
        byte* address = null;
        var handle = view.SafeMemoryMappedViewHandle;
        handle.AcquirePointer(ref address);
        try { return read(new ReadOnlySpan<byte>(address + view.PointerOffset, length), state); }
        finally { handle.ReleasePointer(); }
    }

    public T ReadResponse<T>(int length, ResponseReader<T> read)
        => ReadResponse(length, read, static (response, reader) => reader(response));

    private void ValidateLength(int length)
    {
        if (length < 0 || length > capacity)
            throw new InvalidDataException("CUDA payload exceeds the shared mapping.");
    }

    public void Dispose()
    {
        view.Dispose();
        mapping.Dispose();
        TryDelete(path);
    }

    private static void TryDelete(string path)
    {
        try { File.Delete(path); }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException) { }
    }
}
