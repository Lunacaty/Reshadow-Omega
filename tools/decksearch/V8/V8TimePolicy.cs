using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;

namespace ShadowverseFan.DeckSearch.V8;

// R60. A distribution over decisions given an outcome window, plus a
// distribution over the next use of a visible object *if declined now*.
// These are generators for a paired experiment, never its outcome.
internal sealed class V8TimePolicy
{
    private sealed class Linear
    {
        private readonly float[] _w, _b;
        internal Linear(BinaryReader source, int inputs, int outputs)
        {
            _w=Read(source,inputs*outputs);
            _b=Read(source,outputs);
        }
        internal void Apply(ReadOnlySpan<float> x, Span<float> dst, bool rectify=false)
        {
            for(int i=0;i<_b.Length;++i)
            {
                float z=V8TerminalPrior.Dot(x,_w.AsSpan(i*x.Length,x.Length))+_b[i];
                dst[i]=rectify?MathF.Max(0,z):z;
            }
        }
    }
    private static float[] Read(BinaryReader stream, int length)
    {
        var data=new float[length];
        stream.BaseStream.ReadExactly(MemoryMarshal.AsBytes(data.AsSpan()));
        if(!data.All(float.IsFinite))throw new InvalidDataException("Time policy is not finite");
        return data;
    }
    private readonly Linear _entity,_scene,_context,_query,_action,_combine,_project,_head;
    internal readonly float Cut;
    internal V8TimePolicy(string path,string table)
    {
        using var f=new BinaryReader(File.OpenRead(path));
        if(Encoding.ASCII.GetString(f.ReadBytes(8))!="V8TMP060" ||
           !f.ReadBytes(32).SequenceEqual(SHA256.HashData(File.ReadAllBytes(table))))
            throw new InvalidDataException("Wrong time policy or rule semantics");
        Cut=f.ReadSingle();
        if(!float.IsFinite(Cut) || Cut<=0 || Cut>=1)throw new InvalidDataException("Opportunity cutoff");
        _entity=new(f,51,32);_scene=new(f,105,64);_context=new(f,64,64);_query=new(f,64,6);
        _action=new(f,166,64);_combine=new(f,64,64);_project=new(f,64,64);_head=new(f,64,11);
        // Reconstitute a menu with nonzero ordinal channels. Test both
        // masking and numerical agreement before any real game is started.
        var g=Read(f,15);var x=Read(f,7*51);var a=Read(f,5*166);
        var expected=Read(f,6);var plain=Read(f,5);var control=Read(f,5*6);var use=Read(f,5*4);
        if(f.BaseStream.Position!=f.BaseStream.Length)throw new InvalidDataException("Time policy footer");
        float[] wire=Enumerable.Repeat(.73f,16+7*52+5*172).ToArray();
        g.CopyTo(wire,0);
        for(int j=0;j<7;j++)
        {
            var y=wire.AsSpan(16+j*52,52);
            x.AsSpan(j*51,17).CopyTo(y);
            x.AsSpan(j*51+17,34).CopyTo(y[18..]);
        }
        for(int j=0;j<5;j++)
        {
            var y=wire.AsSpan(16+7*52+j*172,172);
            var b=a.AsSpan(j*166,166);
            b[..12].CopyTo(y);b[12..30].CopyTo(y[15..]);b[30..81].CopyTo(y[34..]);
            b[81..132].CopyTo(y[86..]);b[132..].CopyTo(y[138..]);
        }
        static void Check(float actual, float reference)
        {
            if(!float.IsFinite(actual) || Math.Abs(actual-reference)>.001f+.00005f*Math.Abs(reference))
                throw new InvalidDataException($"Time policy parity {actual} != {reference}");
        }
        Span<float> report=stackalloc float[6],bias=stackalloc float[64],result=stackalloc float[11];
        Context(wire,7,5,report,bias);
        for(int j=0;j<6;j++)Check(report[j],expected[j]);
        for(int j=0;j<5;j++)
        {
            Action(wire.AsSpan(16+7*52+j*172,172),bias,result);
            Check(result[0],plain[j]);
            for(int k=0;k<6;k++)Check(result[0]+result[k+1],control[j*6+k]);
            for(int k=0;k<4;k++)Check(result[k+7],use[j*4+k]);
        }
    }
    private void Context(ReadOnlySpan<float> wire,int e,int n, Span<float> q,Span<float> bias)
    {
        Span<float> f=stackalloc float[105],x=stackalloc float[51],z=stackalloc float[32];
        f.Clear();wire[..15].CopyTo(f);
        f[91..103].Fill(float.NegativeInfinity);
        for(int i=0;i<e;i++)
        {
            var r=wire.Slice(16+52*i,52);
            r[..17].CopyTo(x);r[18..].CopyTo(x[17..]);
            _entity.Apply(x,z,true);
            for(int j=0;j<32;j++)
            {
                f[15+j]+=z[j]/e;
                f[47+j]=MathF.Max(f[47+j],z[j]);
            }
        }
        for(int i=0;i<n;i++)
        {
            var r=wire.Slice(16+52*e+172*i,12);
            for(int j=0;j<12;j++)
            {
                f[79+j]+=r[j]/n;
                f[91+j]=MathF.Max(f[91+j],r[j]);
            }
        }
        f[103]=MathF.Log(1+e);f[104]=MathF.Log(1+n);
        Span<float> h=stackalloc float[64],s=stackalloc float[64];
        _scene.Apply(f,h,true);_context.Apply(h,s,true);_query.Apply(s,q);
        if(!bias.IsEmpty)_project.Apply(s,bias);
    }
    private void Action(ReadOnlySpan<float> r,ReadOnlySpan<float> bias,Span<float> result)
    {
        Span<float> y=stackalloc float[166],z=stackalloc float[64],h=stackalloc float[64];
        r[..12].CopyTo(y);r[15..33].CopyTo(y[12..]);r[34..85].CopyTo(y[30..]);
        r[86..137].CopyTo(y[81..]);r[138..].CopyTo(y[132..]);
        _action.Apply(y,z);
        for(int j=0;j<64;j++)z[j]=MathF.Max(0,z[j]+bias[j]);
        _combine.Apply(z,h,true);
        _head.Apply(h,result);
    }
    private static void Probabilities(Span<float> values)
    {
        float top=values[0],sum=0;
        for(int j=1;j<values.Length;j++)top=MathF.Max(top,values[j]);
        for(int j=0;j<values.Length;j++)sum+=values[j]=MathF.Exp(values[j]-top);
        for(int j=0;j<values.Length;j++)values[j]/=sum;
    }
    internal float Opportunity(ReadOnlySpan<float> wire,int e,int n)
    {
        Span<float> q=stackalloc float[6];
        Context(wire,e,n,q,Span<float>.Empty);
        Probabilities(q);
        return q[1]+q[2]+q[4];
    }
    internal float CloseNow(ReadOnlySpan<float> wire,int e,int n)
    {
        Span<float> q=stackalloc float[6];
        Context(wire,e,n,q,Span<float>.Empty);
        Probabilities(q);
        return q[0];
    }
    internal readonly record struct Option(int Window, float Scale, float Wait);
    internal int Choose(ReadOnlySpan<float> wire,int e,int n,Option option,Span<float> scores,
                        out bool delayed, out bool altered)
    {
        Span<float> q=stackalloc float[6],b=stackalloc float[64],r=stackalloc float[11];
        Context(wire,e,n,q,b);
        int best=0,before=0,original=0;float high=float.NegativeInfinity,plain=float.NegativeInfinity;
        for(int i=0;i<n;i++)
        {
            var y=wire.Slice(16+52*e+172*i,172);
            Action(y,b,r);
            float z=r[0];
            if(z>plain){plain=z;original=i;}
            if(option.Scale!=0)
            {
                // Conditioning can propose playing toward a horizon or
                // avoiding what the model associates with an early loss.
                z+=option.Scale*Math.Clamp(r[1+option.Window],-4.5f,4.5f);
            }
            if(z>high){high=z;before=i;}
            if(option.Wait!=0 && y[16]>0 && y[17]>0)
            {
                // This auxiliary distribution exists only for visible
                // hand subjects. No item is locked, including on a prompt.
                Probabilities(r[7..11]);
                z-=option.Wait*(r[8]+r[9]);
            }
            scores[i]=z;
            if(z>scores[best])best=i;
        }
        delayed=before!=best;
        altered=original!=best;
        return best;
    }
}
