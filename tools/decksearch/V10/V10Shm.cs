using System.Buffers.Binary;
using System.IO.MemoryMappedFiles;
using System.Net.Sockets;

namespace ShadowverseFan.DeckSearch.V10;

/// <summary>Local-only carrier for the identical ragged V10Live frame codec.</summary>
internal sealed class V10Shm : IDisposable
{
    private readonly string _filePath, _socketPath;
    private readonly FileStream _file;
    private readonly MemoryMappedFile _map;
    private readonly MemoryMappedViewStream _arena;
    private readonly Socket _listener;
    private readonly NetworkStream _commands;

    internal Stream Input => _commands;
    internal Stream Output { get; }

    private V10Shm(string filePath, string socketPath, FileStream file, MemoryMappedFile map,
        MemoryMappedViewStream arena, Socket listener, NetworkStream commands, long capacity)
    {
        (_filePath, _socketPath, _file, _map, _arena, _listener, _commands) =
            (filePath, socketPath, file, map, arena, listener, commands);
        Output = new ArenaWriter(arena, commands, capacity);
    }

    internal static V10Shm Accept(string filePath, string socketPath, long capacity)
    {
        if (!OperatingSystem.IsLinux() || !BitConverter.IsLittleEndian)
            throw new PlatformNotSupportedException("V10 SHM requires little-endian Linux.");
        if (capacity < 4096) throw new ArgumentOutOfRangeException(nameof(capacity));
        filePath = Path.GetFullPath(filePath);
        socketPath = Path.GetFullPath(socketPath);
        string parent = Path.GetDirectoryName(filePath);
        if (!string.Equals(parent, Path.GetDirectoryName(socketPath), StringComparison.Ordinal) ||
            (File.GetUnixFileMode(parent) & (UnixFileMode.GroupRead | UnixFileMode.GroupWrite |
                UnixFileMode.GroupExecute | UnixFileMode.OtherRead | UnixFileMode.OtherWrite |
                UnixFileMode.OtherExecute)) != 0)
            throw new IOException("V10 SHM requires a caller-created private directory for the arena and doorbell.");

        bool bound = false, created = false;
        FileStream file = null;
        MemoryMappedFile map = null;
        MemoryMappedViewStream arena = null;
        Socket listener = null;
        NetworkStream commands = null;
        try
        {
            file = new FileStream(filePath, new FileStreamOptions {
                Mode=FileMode.CreateNew, Access=FileAccess.ReadWrite, Share=FileShare.Read,
                UnixCreateMode=UnixFileMode.UserRead|UnixFileMode.UserWrite
            });
            created = true;
            file.SetLength(capacity);
            map = MemoryMappedFile.CreateFromFile(file, null, capacity, MemoryMappedFileAccess.ReadWrite,
                HandleInheritability.None, leaveOpen: true);
            arena = map.CreateViewStream(0, capacity, MemoryMappedFileAccess.Write);
            listener = new Socket(AddressFamily.Unix, SocketType.Stream, ProtocolType.Unspecified);
            listener.Bind(new UnixDomainSocketEndPoint(socketPath));
            bound = true;
            File.SetUnixFileMode(socketPath, UnixFileMode.UserRead|UnixFileMode.UserWrite);
            listener.Listen(1);
            commands = new NetworkStream(listener.Accept(), ownsSocket:true);
            return new V10Shm(filePath,socketPath,file,map,arena,listener,commands,capacity);
        }
        catch
        {
            commands?.Dispose(); listener?.Dispose(); arena?.Dispose(); map?.Dispose(); file?.Dispose();
            if (bound) File.Delete(socketPath);
            if (created) File.Delete(filePath);
            throw;
        }
    }

    public void Dispose()
    {
        Output.Dispose();
        _commands.Dispose(); _listener.Dispose(); _arena.Dispose(); _map.Dispose(); _file.Dispose();
        File.Delete(_socketPath);
        File.Delete(_filePath);
    }

    private sealed class ArenaWriter(MemoryMappedViewStream arena, Stream doorbell, long capacity) : Stream
    {
        private long _extent;
        private bool _failed;
        public override bool CanRead => false;
        public override bool CanSeek => false;
        public override bool CanWrite => true;
        public override long Length => throw new NotSupportedException();
        public override long Position
        {
            get => throw new NotSupportedException();
            set => throw new NotSupportedException();
        }

        public override void Write(ReadOnlySpan<byte> buffer)
        {
            if (buffer.Length > capacity - _extent)
            {
                _failed = true;
                throw new IOException("V10 SHM frame exceeds arena bytes; use a larger arena or use pipe transport. No legal row was truncated.");
            }
            arena.Write(buffer);
            _extent += buffer.Length;
        }

        public override void Write(byte[] buffer, int offset, int count) => Write(buffer.AsSpan(offset,count));

        public override void Flush()
        {
            if (_failed || _extent == 0) return;
            // OS manages coherence of the two mappings; a disk synchronization
            // is unnecessary. Publish extent only after completing all writes.
            Thread.MemoryBarrier();
            Span<byte> header = stackalloc byte[8];
            BinaryPrimitives.WriteInt64LittleEndian(header,_extent);
            doorbell.Write(header);
            _extent = 0;
            arena.Position = 0;
        }

        public override int Read(byte[] buffer,int offset,int count) => throw new NotSupportedException();
        public override long Seek(long offset,SeekOrigin origin) => throw new NotSupportedException();
        public override void SetLength(long value) => throw new NotSupportedException();
    }
}
