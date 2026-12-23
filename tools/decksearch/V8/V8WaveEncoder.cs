using System.Security.Cryptography;
using System.Text;

namespace ShadowverseFan.DeckSearch.V8;

// Tensor transport for batched natural self-play. Inputs here deliberately
// consist only of the same visible snapshot/legal menu accepted by serve_v8.
// No game state, deck ID, engine RNG or future is available to this encoder.
internal sealed class V8WaveEncoder
{
    internal const int G=16, E=52, A=172;
    private readonly Dictionary<int,float[]> _sem = new();
    private readonly Dictionary<int,int> _roles = new();
    internal int RoleRow(int id) => _roles.GetValueOrDefault(id);
    internal V8WaveEncoder(string table)
    {
        using var f=new BinaryReader(File.OpenRead(table));
        if (f.ReadInt32()!=0x3853454D) throw new InvalidDataException("semantics header");
        int count=f.ReadInt32();
        if (count is <=0 or >10000) throw new InvalidDataException("semantics count");
        for (int k=0;k<count;++k)
        {
            int id=f.ReadInt32(); float[] d=new float[96];
            for(int j=0;j<d.Length;++j) d[j]=f.ReadSingle();
            _sem.Add(id,d);
            _roles.Add(id,k+1);
        }
        if(f.BaseStream.Position!=f.BaseStream.Length)throw new InvalidDataException("semantics footer");
    }
    private static float Norm(int i, int n)=>Math.Clamp((float)i/n,-2,2);
    private static int Bucket(string s,int n)=>(int)(BitConverter.ToUInt32(SHA256.HashData(Encoding.UTF8.GetBytes(s)),0)%n);

    internal void Encode(V8ActorStateSnapshot v,List<V8LegalActionFeat> menu,Span<float> dst,int width)
    {
        dst.Clear();
        dst[0]=Norm(v.TurnNumber,10); dst[1]=Norm(v.OwnLeaderLife,20); dst[2]=Norm(v.EnemyLeaderLife,20);
        dst[3]=Norm(v.OwnPp,10); dst[4]=Norm(v.OwnMaxPp,10); dst[5]=Norm(v.OwnBonusPp,2);
        dst[6]=Norm(v.OwnEp,3); dst[7]=Norm(v.OwnSep,3); dst[8]=Norm(v.OwnCombo,10);
        dst[9]=Norm(v.OwnShadow,20); dst[10]=Norm(v.OwnHandCount,9); dst[11]=Norm(v.OwnDeckCount,40);
        dst[12]=Norm(v.EnemyHandCount,9); dst[13]=Norm(v.EnemyDeckCount,40);
        dst[14]=Norm(v.EnemyCemeteryCount,20); dst[15]=v.Actor==0?1:-1;
        var slots=new Dictionary<int,int>(v.VisibleEntities.Count);
        for(int i=0;i<v.VisibleEntities.Count;++i)
        {
            var e=v.VisibleEntities[i]; slots.Add(e.EntityId,i+1);
            Span<float> row=dst.Slice(G+E*i,E);
            row[0]=e.IsSelf?1:-1;
            row[e.Zone switch{"hand"=>1,"board"=>2,"crest"=>3,"ex"=>4,_=>5}]=1;
            row[6]=Norm(e.Cost,10); row[7]=Norm(e.Attack,10);row[8]=Norm(e.Life,10); row[9]=Norm(e.MaxLife,10);
            row[10]=e.IsEvolved?1:0;row[11]=e.IsSuperEvolved?1:0;row[12]=e.CanAttack?1:0;
            row[13]=e.HasWard?1:0;row[14]=e.HasStorm?1:0;row[15]=e.HasRush?1:0;row[16]=e.HasBarrier?1:0;
            if(_sem.TryGetValue(e.CardId,out var meaning))meaning.AsSpan(0,32).CopyTo(row[20..]);
            row[17]=Norm(i+1,32);row[18]=row[21]-row[6];row[19]=1;
        }
        for(int i=0;i<menu.Count;++i)
        {
            var a=menu[i]; Span<float> row=dst.Slice(G+width*E+A*i,A);
            string kind=a.Kind.Replace("_","").ToLowerInvariant();
            int index=kind switch {"playcard"=>0,"engageamulet"=>1,"fusecards"=>2,"evolve"=>3,
                "superevolve"=>4,"useextrapp"=>5,"attack"=>6,"endturn"=>7,_=>-1};
            if(index>=0)row[index]=1;
            else if(kind.StartsWith("choice",StringComparison.Ordinal)){row[0]=-1;row[1]=Bucket(kind,127)/127f;}
            else throw new InvalidDataException("unsupported action kind");
            row[8]=Norm(a.EffectiveCost,10);row[9]=Norm(a.MaterialCount,8);
            row[10]=a.SubjectEntityId>=0?1:0;row[11]=a.TargetEntityId>=0?1:0;
            int s=slots.GetValueOrDefault(a.SubjectEntityId),t=slots.GetValueOrDefault(a.TargetEntityId);
            row[12]=Norm(s,32); row[13]=Norm(t,32); row[15]=a.TargetEntityId>=0 && t==0?1:0;
            if(s!=0)dst.Slice(G+(s-1)*E,E).CopyTo(row[16..]);
            if(t!=0)dst.Slice(G+(t-1)*E,E).CopyTo(row[(16+E)..]);
            if(a.SubjectCardId>=0 && (s!=0 || kind.StartsWith("choicediscover",StringComparison.Ordinal)))
            {
                var target=row.Slice(36,32);
                if(_sem.TryGetValue(a.SubjectCardId,out var meaning))
                    meaning.AsSpan(kind=="fusecards"?32:kind=="engageamulet"?64:0,32).CopyTo(target);
                else target.Clear();
            }
            if(a.MaterialEntityIds is {Count:>0} mats)
            {
                var ids=mats.Select(x=>slots.GetValueOrDefault(x)).Order().ToArray();
                int count=0;
                var summary=row[(16+E*2)..];
                foreach(int slot in ids)
                {
                    if(slot==0) continue;
                    var e=dst.Slice(G+(slot-1)*E,E);
                    for(int k=0;k<E;++k) summary[k]+=e[k];
                    count++;
                }
                if(count>0)for(int k=0;k<E;++k)summary[k]/=count;
                row[14]=index<0 && count==0?Norm(a.Index,32):Bucket(string.Join(",",ids),4096)/4096f;
            }
            else if(index<0) row[14]=Norm(a.Index,32);
        }
    }
}

