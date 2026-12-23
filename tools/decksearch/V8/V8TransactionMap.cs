using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;

namespace ShadowverseFan.DeckSearch.V8;

// The score ranks *opportunities*, not actions. It is the estimated
// probability that all four factual outcomes would not be identical.
// The engine still has to establish the sign of any proposed change.
internal sealed class V8TransactionMap
{
    private sealed class Dense(BinaryReader file,int d,int width)
    {
        private readonly float[] _weight=Read(file,d*width),_bias=Read(file,width);
        internal void Run(ReadOnlySpan<float> x,Span<float> y,bool silu=false)
        {
            for(int j=0;j<_bias.Length;j++)
            {
                float value=V8TerminalPrior.Dot(x,_weight.AsSpan(j*x.Length,x.Length))+_bias[j];
                y[j]=silu?Activate(value):value;
            }
        }
    }
    private static float Activate(float x)=>x/(1+MathF.Exp(-x));
    private static float[] Read(BinaryReader f,int n)
    {
        float[] r=new float[n];f.BaseStream.ReadExactly(MemoryMarshal.AsBytes(r.AsSpan()));
        if(r.Any(x=>!float.IsFinite(x)))throw new InvalidDataException("invalid joint head");
        return r;
    }
    private sealed class Expert
    {
        private readonly Dense p,q,u,v,j,k;
        private readonly float[] scale,bias;
        internal Expert(BinaryReader f)
        {
            p=new(f,423,64);scale=Read(f,64);bias=Read(f,64);q=new(f,64,32);
            u=new(f,166,48);v=new(f,48,32);j=new(f,160,80);k=new(f,80,16);
        }
        internal float Predict(ReadOnlySpan<float> row)
        {
            Span<float> state=stackalloc float[64],tmp=stackalloc float[48],input=stackalloc float[160];
            Span<float> hidden=stackalloc float[80],scores=stackalloc float[16];
            p.Run(row[..423],state);
            float sum=0,var=0;
            for(int i=0;i<64;i++)sum+=state[i];
            sum/=64;
            for(int i=0;i<64;i++){float h=state[i]-sum;var+=h*h;}
            float inv=1/MathF.Sqrt(var/64+1e-5f);
            for(int i=0;i<64;i++)state[i]=Activate((state[i]-sum)*inv*scale[i]+bias[i]);
            q.Run(state,input[..32]);
            u.Run(row[423..589],tmp,true);v.Run(tmp,input[32..64]);
            u.Run(row[589..755],tmp,true);v.Run(tmp,input[64..96]);
            for(int i=0;i<32;i++)
            {
                input[i+96]=input[i+64]-input[i+32];input[i+128]=input[i]*input[i+96];
            }
            j.Run(input,hidden,true);k.Run(hidden,scores);
            float top=scores[0];
            for(int i=1;i<16;i++)top=MathF.Max(top,scores[i]);
            float z=0,t=0;
            for(int i=0;i<16;i++){float w=MathF.Exp(scores[i]-top);z+=w;if(i>0&&i<15)t+=w;}
            return t/z;
        }
    }
    private readonly Expert[] _models;
    internal readonly float Cut;
    internal V8TransactionMap(string source,string table)
    {
        using var f=new BinaryReader(File.OpenRead(source));
        if(Encoding.ASCII.GetString(f.ReadBytes(8))!="V8ASK071" ||
           !SHA256.HashData(File.ReadAllBytes(table)).AsSpan().SequenceEqual(f.ReadBytes(32)))
            throw new InvalidDataException("unknown public transaction map");
        Cut=f.ReadSingle();
        if(!(Cut>0 && Cut<1))throw new InvalidDataException("bad map cutoff");
        _models=[new(f),new(f),new(f)];
        if(f.BaseStream.Position!=f.BaseStream.Length)throw new InvalidDataException("extra data");
    }
    private static float Q(float f)=>(float)(Half)f;
    private static void Action(ReadOnlySpan<float> z,Span<float> dst)
    {
        int j=0;
        for(int i=0;i<172;i++)if(i is not (12 or 13 or 14 or 33 or 85 or 137))dst[j++]=Q(z[i]);
    }
    internal float Score(ReadOnlySpan<float> wire,int e,int primary,int second)
    {
        Span<float> z=stackalloc float[755];
        for(int i=0;i<15;i++)z[i]=Q(wire[i]);
        for(int bucket=0;bucket<4;bucket++)
        {
            var mean=z.Slice(15+bucket*102,51);var max=z.Slice(66+bucket*102,51);
            mean.Clear();max.Fill(float.NegativeInfinity);
            int n=0;
            for(int j=0;j<e;j++)
            {
                var x=wire.Slice(16+j*52,52);
                int group=x[0]>0 && x[1]>0?0:x[2]>0?(x[0]>0?1:2):3;
                if(group!=bucket)continue;
                n++;
                for(int t=0;t<51;t++)
                {
                    float w=Q(x[t<17?t:t+1]);mean[t]+=w;max[t]=MathF.Max(max[t],w);
                }
            }
            for(int t=0;t<51;t++)
            {
                if(n>0)mean[t]/=n;
                if(n<e)max[t]=MathF.Max(0,max[t]);
            }
        }
        Action(wire.Slice(16+e*52+primary*172,172),z[423..589]);
        Action(wire.Slice(16+e*52+second*172,172),z[589..]);
        float p=0;foreach(var expert in _models)p+=expert.Predict(z);return p/_models.Length;
    }
    internal static int ExportScores(string path,string table,string pathIn,string pathOut)
    {
        var model=new V8TransactionMap(path,table);
        using var f=new BinaryReader(File.OpenRead(pathIn));
        using var w=new BinaryWriter(new FileStream(pathOut,FileMode.CreateNew));
        while(f.BaseStream.Position<f.BaseStream.Length)
        {
            int e=f.ReadInt32(),m=f.ReadInt32(),a=f.ReadInt32(),b=f.ReadInt32();
            if(e<1 || e>1024 || m<2 || m>4096 || a==b || (uint)a>=m || (uint)b>=m)
                throw new InvalidDataException("bad visible row");
            var values=Read(f,16+e*52+m*172);
            w.Write(model.Score(values,e,a,b));
        }
        return 0;
    }
}
