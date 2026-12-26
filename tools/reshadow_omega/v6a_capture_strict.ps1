#requires -Version 7.4
# V6 A label fixture only. Fresh native policy self-play, no teacher/optimizer.
[CmdletBinding()]param(
 [string]$ActorRnet='game/.omega-work/pure-queue-dot-gen34/g04-learn/learner/policy_v2_raw.rnet',
 [string]$ActorSha='8FEA109B4BF9C7BE3CE9BBB85558219B465B3BFBD73714FE593BB279F3D7B67E',
 [int[]]$Seeds=@(2026120903,2026120904)
)
if($Seeds.Count -ne 2 -or $Seeds[0] -eq $Seeds[1] -or ($Seeds|Where-Object {$_ -lt 1})){throw 'require two distinct positive seeds'}
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
$repo=(Resolve-Path '.').Path
$dll=Join-Path $repo 'tools/decksearch/bin/Release/net10.0/DeckSearch.dll'
$roster=Join-Path $repo 'game/.omega-work/pure-launch-dot-20261209-01/rosters.json'
if((Get-FileHash $dll).Hash -cne '637872C1E4F2D6CB676B9EFE5F73A087CBC3E083DDAB239720D615AB51CB14BB' -or (Get-FileHash $roster).Hash -cne 'B8A4E55FD14E095BD75B9C1EDB690456BC2FA0F83373AEDF0CC174E897167BA1'){throw 'engine or roster pin mismatch'}
$old=[Environment]::CurrentDirectory
$net=$null
try {
[Environment]::CurrentDirectory=$repo
$asm=[Reflection.Assembly]::LoadFrom($dll)
$flags=[Reflection.BindingFlags]'Public,NonPublic,Static,Instance'
function T([string]$s){$asm.GetType("ShadowverseFan.DeckSearch.$s",$true)}
$pipe=T 'Omega.OmegaTrainingPipeline'
$gr=(T 'Stage1SelfTest').GetMethod('FindGameRoot',$flags).Invoke($null,@())
$settings=$pipe.GetMethod('CreateStandardSubsetSettings',$flags).Invoke($null,@($gr))
$pool=$settings.GetType().GetMethod('LoadPool',$flags).Invoke($settings,@($gr))
$view=$pool.GetType().GetMethod('ToCardPoolView',$flags).Invoke($pool,@())
$ladder=$pipe.GetMethod('LoadCuratedLadderDecks',$flags).Invoke($null,@($gr,$pool,$view,$settings))
$names=(Get-Content -Raw -Encoding utf8 $roster|ConvertFrom-Json).train.deck.name
$d=@(foreach($name in $names){$list=@($ladder|Where-Object {$_.Deck.Name -ceq $name});if($list.Count -ne 1){throw 'ambiguous roster name'};$list[0]})
$actionsFn=(T 'Arena').GetMethod('LegalActions',$flags)
$catalogFn=(T 'Omega.OmegaReplayTrace').GetMethod('ActionContext',$flags)
function PublicView($state,[int]$p){
  $hand=@(foreach($c in $state.Players[$p].Hand){[ordered]@{entity=[int]$c.EntityId;card=[int]$c.Def.CardId}})
  [ordered]@{actor=$p;pp=[int]$state.ReadCounter($p,$state.Schema.Counter('pp'));combo=[int]$state.ReadCounter($p,$state.Schema.Counter('combo'));ownHp=[int]$state.Players[$p].Leader.Life;foeHp=[int]$state.Players[1-$p].Leader.Life;hand=$hand}
}
$base=Join-Path $repo 'game/.omega-work/pure-launch-dot-20261209-01/genesis/genesis_base_vocab.json'
$actorPath=(Resolve-Path -LiteralPath $ActorRnet).Path
$actorPin=(Get-FileHash $actorPath).Hash
if($actorPin -cne $ActorSha.ToUpperInvariant() -or (Get-FileHash $base).Hash -cne '4BF18C09DF47368C640F86D8C030FC01D27C76F4C5442FE1A9214F3A16389DCA'){throw 'actor/vocab hash'}
$baseJson=Get-Content -Raw -Encoding utf8 $base | ConvertFrom-Json -AsHashtable
$tok=[Collections.Generic.Dictionary[string,int]]::new()
foreach($k in $baseJson.tokenVocab.Keys){$tok.Add($k,[int]$baseJson.tokenVocab[$k])}
$enc=(T 'Omega.OmegaEncoder').GetConstructors($flags).Where({!$_.IsStatic})[0].Invoke(@($pool,$tok))
if(($baseJson.baseCardIds -join ',') -cne ($enc.IndexToCardId -join ',')){throw 'card index drift'}
$encFn=$enc.GetType().GetMethod('EncodeFullMainPhase',$flags)
$actorPath=[string]$actorPath;$net=(T 'Omega.NativeSimdInferencer').GetConstructors($flags).Where({$_.GetParameters().Count -eq 2})[0].Invoke(@($actorPath.PSObject.BaseObject,$null))
$evalFn=$net.GetType().GetMethods($flags).Where({$_.Name -eq 'Evaluate' -and $_.GetParameters().Count -eq 1})[0]
function B64([Array]$a){$b=[byte[]]::new([Buffer]::ByteLength($a));[Buffer]::BlockCopy($a,0,$b,0,$b.Length);[Convert]::ToBase64String($b)}
if(![BitConverter]::IsLittleEndian){throw 'unsupported endianness'}
function Pack($o){$h=[ordered]@{};foreach($key in 'CardIndices','PadMask','EntityFeatures','OwnDeckBag','ObservedOppBag','ActionKinds','ActionSrcTokens','ActionDstTokens','ActionFeatures','LegalActionMask'){$h[$key]=B64 $o.$key};$h.OpponentClanIdx=[int]$o.OpponentClanIdx;$h}
function ProjectStrict($o){
   $oldFeatures=[float[]]$o.EntityFeatures.Clone()
   [Array]::Clear($o.EntityFeatures);[Array]::Clear($o.OwnDeckBag);[Array]::Clear($o.ObservedOppBag)
   for($i=0;$i -lt $o.PadMask.Length;$i++){
     $b=$i*56;$zone=[int]$oldFeatures[$b]
     if($i -lt 3){
        $o.CardIndices[$i]=-1;$o.PadMask[$i]=$false;$o.EntityFeatures[$b]=[float]($i+1)
        if($i -eq 0){foreach($f in 1,2,3,4,5,6,7,12,18){$o.EntityFeatures[$f]=$oldFeatures[$f]}}
     }elseif(!$o.PadMask[$i] -and $zone -in 4,6,7){
        [Array]::Copy($oldFeatures,$b,$o.EntityFeatures,$b,10)
     }else{$o.PadMask[$i]=$true;$o.CardIndices[$i]=-1}
   }
   $af=[float[]]$o.ActionFeatures.Clone();[Array]::Clear($o.ActionFeatures)
   for($i=0;$i -lt $o.ActionCount;$i++){
      $b=$i*28;foreach($f in 19,24,25,26){$o.ActionFeatures[$b+$f]=$af[$b+$f]}
   }
}
foreach($seed in $Seeds){
 $rng=[Random]::new($seed -bxor 1562217);$first=$seed%2
 $s=$pool.GetType().GetMethods($flags).Where({$_.Name -eq 'CreateBattleState' -and $_.GetParameters().Count -eq 4})[0].Invoke($pool,@($seed,$view,$false,$false))
 $runnerType=$asm.GetType('ShadowverseFan.KernelV3.Battle.MatchRunner',$true)
 $r=$runnerType.GetConstructors()[0].Invoke(@($s,$null))
 $r.StartWithProfiles($first,$d[0].Deck,$d[0].Profile,$d[1].Deck,$d[1].Profile)
 $n=0;$prompts=0;$rows=[Collections.Generic.List[object]]::new()
 while($r.Phase.ToString() -ne 'Finished'){
   if($prompts+$n -ge 900 -or $r.Vm.Status.ToString() -eq 'Faulted' -or $s.UnresolvedSpawnCount -ne 0){throw 'incomplete game, refusing rows'}
   $prompt=$r.PendingChoice
   if($null -ne $prompt){
      $prompts++;$ids=[int[]]@($prompt.Candidates|Select-Object -Unique)
      for($i=$ids.Length-1;$i -gt 0;$i--){$j=$rng.Next(0,$i+1);$ids[$i],$ids[$j]=$ids[$j],$ids[$i]}
      $cnt=$rng.Next([int]$prompt.MinSelect,1+[Math]::Min([int]$prompt.MaxSelect,$ids.Length))
      $picked=[int[]]@($ids|Select-Object -First $cnt)
      if(!$r.SubmitChoice($prompt.ChoiceId,$picked)){throw 'choice rejected'}
      continue
   }
   if($r.Phase.ToString() -eq 'Mulligan'){$r.ConfirmMulligan();continue}
   if($r.Phase.ToString() -ne 'Playing' -or $r.IsWaitingForInput){throw 'unknown source phase'}
   $a=$actionsFn.Invoke($null,@($r));if($a.Count -lt 1){throw 'empty catalog'}
   $owner=[int]$r.ActivePlayer;$obs=$encFn.Invoke($enc,@($r,$a.PSObject.BaseObject,$owner,$null,$null))
   ProjectStrict $obs
   $logits=$evalFn.Invoke($net,@($obs)).PolicyLogits
   if($logits.Length -ne $a.Count -or $obs.ActionCount -ne $a.Count){throw 'catalog length mismatch'}
   $mx=($logits|Measure-Object -Maximum).Maximum;$mass=0.0;$cum=@(foreach($v in $logits){if(![float]::IsFinite($v)){throw 'nonfinite'};$mass += [Math]::Exp([double]$v-$mx);$mass})
   $u=$rng.NextDouble()*$mass;$idx=0;while($idx -lt $a.Count-1 -and $cum[$idx] -le $u){$idx++}
   if(!$obs.LegalActionMask[$idx]){throw 'illegal policy pick'};$chosen=$a[$idx]
   $argv=[object[]]::new(1);$argv[0]=$a.PSObject.BaseObject
   $catalog=$catalogFn.Invoke($null,$argv)
   $before=PublicView $s $owner
   $ok=$r.Execute($chosen)
   if(!$ok -or $r.Vm.Status.ToString() -eq 'Faulted' -or $s.UnresolvedSpawnCount -ne 0){throw 'action rejected / fault'}
   $status=if($r.IsWaitingForInput -or $null -ne $r.PendingChoice){'pending'}elseif($r.Phase.ToString() -eq 'Finished'){'terminal'}elseif($owner -ne $r.ActivePlayer -or $chosen.Kind.ToString() -eq 'EndTurn'){'turn_boundary'}elseif($r.Phase.ToString() -eq 'Playing'){'resolved'}else{'unknown'}
   $after=if($status -in 'resolved','terminal'){PublicView $s $owner}else{$null}
   $n++;$rows.Add([ordered]@{ordinal=$n;catalog=$catalog;index=$idx;legalCount=$a.Count;kind=$chosen.Kind.ToString();nativeLogit=[double]$logits[$idx];input=$(if($null -ne $after){Pack $obs}else{$null});status=$status;before=$before;after=$after})
 }
 $winner=[int]$r.Winner()
 if($winner -notin 0,1,-2 -or $s.UnresolvedSpawnCount -ne 0 -or $r.Vm.Status.ToString() -eq 'Faulted'){throw 'invalid game'}
 [ordered]@{schema='reshadow.v6a.strict_public_action_capture.v1';seed=$seed;first=$first;actor='native-v5-strict-public-softmax-temp1-both-seats';actorSha=$actorPin;deckNames=$names;engine=(Get-FileHash $dll).Hash;roster=(Get-FileHash $roster).Hash;prompts=$prompts;complete=$true;rows=$rows}|ConvertTo-Json -Depth 12 -Compress
}
}catch{throw "$($_.InvocationInfo.ScriptLineNumber): $($_.Exception.Message)"}finally{if($null -ne $net){$net.Dispose()};[Environment]::CurrentDirectory=$old}