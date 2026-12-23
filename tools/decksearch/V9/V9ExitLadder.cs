using System;
using System.Collections.Generic;
using System.Linq;
namespace ShadowverseFan.DeckSearch.V9;

/// A single public teacher trajectory and autonomous "exit now" children.
/// If the teacher and student agree they share not only the score but the
/// exact actions so far. A new child is necessary only at a genuine change.
/// No score, seed, private observation or card identifier reaches this object.
internal sealed class V9ExitLadder
{
    public const string Version = "v9.exit-ladder/1";
    public const int MaxCuts = 12;
    private readonly int[] _grid;
    private readonly int _start, _window, _maxCuts;
    private readonly List<int> _at = new();
    private readonly List<int> _turns = new();
    private int _next;
    private int _last;
    public int Agreement { get; private set; }
    public int Defer { get; private set; }
    public int Cuts => _at.Count;
    public IReadOnlyList<int> At => _at;
    public IReadOnlyList<int> Turns => _turns;
    public bool Training => _grid == null;
    public bool Done => Training && (_last >= _start + _window - 1 || Cuts >= _maxCuts);
    public int[] ExitRoles { get; }

    private V9ExitLadder(int start, int window, int cuts, int[] grid)
    {
        _start=start; _window=window; _maxCuts=cuts; _grid=grid;
        ExitRoles=grid == null ? Array.Empty<int>() : new int[grid.Length];
    }

    public static V9ExitLadder Practice(int start,int window,int maxCuts)
    {
        if (start<1 || start>9998 || window is <1 or >64 || maxCuts is <1 or >MaxCuts || maxCuts>window)
            throw new ArgumentException("Invalid handoff ladder window or cut count.");
        return new V9ExitLadder(start,window,maxCuts,null);
    }

    public static V9ExitLadder Exits(int[] grid)
    {
        // Last cutoff is the continuing lane. At most grid.Length - 1 children.
        if (grid.Length<2 || grid[0]!=0 || grid[^1]>9999 || grid.Length>MaxCuts+1 ||
            !grid.SequenceEqual(grid.Distinct().Order()))
            throw new ArgumentException("Shared exits need ordered distinct cutoffs from zero.");
        return new V9ExitLadder(1,0,grid.Length-1,grid);
    }

    /// Returns 0 to keep a common prefix, else 2+i for the next free child.
    public int Record(int decision,int turn,int proposed,int student)
    {
        if (Done || decision != (_last==0 ? _start : _last+1))
            throw new InvalidOperationException("Non-contiguous teacher decisions.");
        _last=decision;
        if (proposed<0) { Defer++; return 0; }
        if (proposed==student) { Agreement++; return 0; }
        if (!Training && (_next==_grid.Length || _grid[_next]>=decision)) return 0;
        if (Cuts>=_maxCuts) throw new InvalidOperationException("Too many forks.");
        int role=2+Cuts;
        if (!Training)
            while (_next<_grid.Length && _grid[_next]<decision) ExitRoles[_next++]=role;
        _at.Add(decision);
        _turns.Add(turn);
        return role;
    }
}
