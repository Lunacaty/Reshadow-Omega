#requires -Version 7.4
# Independent V6 zero-search checkpoint test. This script writes only stdout.
[CmdletBinding()]param(
  [Parameter(Mandatory)][string]$CandidateRnet,
  [Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$CandidateSha,
  [ValidateRange(0,13)][int]$SeedIndex=0,
  [switch]$InspectNative
)
Set-StrictMode -Version Latest
$ErrorActionPreference='Stop'
function Pin([string]$path,[string]$expected){
  if((Get-FileHash -LiteralPath $path).Hash -cne $expected.ToUpperInvariant()){throw "hash mismatch: $path"}
}
$repo=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$run=Join-Path $repo 'game/.omega-work/v6-research-dot-20261209-02'
$g=Join-Path $run 'genesis'
$plan=Join-Path $run 'plan.json'
Pin $plan '8c5ca87a665ebe7262a61f5c22b5566bf691dc7e81972b340849b01124beab6d'
$seed=[int](Get-Content -LiteralPath $plan -Raw | ConvertFrom-Json).seeds.holdout[$SeedIndex]
$dll=Join-Path $repo 'tools/decksearch/bin/Release/net10.0/DeckSearch.dll'
$roster=Join-Path $repo 'game/.omega-work/pure-launch-dot-20261209-01/rosters.json'
Pin $dll '637872c1e4f2d6cb676b9efe5f73a087cbc3e083ddab239720d615ab51cb14bb'
Pin $roster 'b8a4e55fd14e095bd75b9c1edb690456bc2fa0f83373aedf0cc174e897167ba1'
$base=Join-Path $g 'genesis_base_vocab.json'
$genesis=Join-Path $g 'genesis.rnet'
$baseRnetSha='5f820ee7e7b70404fe954509f57bcb6596b1183d43c2bb521a10179b5df2955a'
Pin $base '4bf18c09df47368c640f86d8c030fc01d27c76f4c5442fe1a9214f3a16389dca'
Pin $genesis $baseRnetSha
$lease=[IO.Path]::GetFullPath((Resolve-Path -LiteralPath $CandidateRnet).Path)
if(!$InspectNative -and (!$lease.StartsWith($run+'\',[StringComparison]::OrdinalIgnoreCase) -or $CandidateSha -ieq $baseRnetSha)){throw 'a separate run-local candidate RNET required'}
Pin $lease $CandidateSha
$old=[Environment]::CurrentDirectory
$baseNet=$null;$newNet=$null
$proc=[Diagnostics.Process]::GetCurrentProcess();$aff=$proc.ProcessorAffinity
try {
[Environment]::CurrentDirectory=$repo
$mask=$aff.ToInt64();$low=$mask -band (-$mask);if($low -le 0){throw 'no CPU affinity'};$proc.ProcessorAffinity=[intptr]$low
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

$baseJson=Get-Content -Raw -Encoding utf8 -LiteralPath $base | ConvertFrom-Json -AsHashtable
$tok=[Collections.Generic.Dictionary[string,int]]::new()
foreach($k in $baseJson.tokenVocab.Keys){$tok.Add($k,[int]$baseJson.tokenVocab[$k])}
$enc=(T 'Omega.OmegaEncoder').GetConstructors($flags).Where({!$_.IsStatic})[0].Invoke(@($pool,$tok))
if(($baseJson.baseCardIds -join ',') -cne ($enc.IndexToCardId -join ',')){throw 'card index drift'}
$encFn=$enc.GetType().GetMethod('EncodeFullMainPhase',$flags)
$ctor=(T 'Omega.NativeSimdInferencer').GetConstructors($flags).Where({$_.GetParameters().Count -eq 2})[0]
$baseNet=$ctor.Invoke(@($genesis.PSObject.BaseObject,$null))
$newNet=$ctor.Invoke(@($lease.PSObject.BaseObject,$null))
if($baseNet.BackendName -cne $newNet.BackendName -or $baseNet.NumCards -ne $newNet.NumCards -or $newNet.NumCards -ne $enc.NumCards){throw 'native executable and candidate not structurally compatible'}
$evalFn=$newNet.GetType().GetMethods($flags).Where({$_.Name -eq 'Evaluate' -and $_.GetParameters().Count -eq 1})[0]
if($InspectNative){[ordered]@{schema='reshadow-v6-native-check/v1';seed=$null;noGames=$true;backend=$newNet.BackendName;candidate=$CandidateSha}|ConvertTo-Json -Compress;return}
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

function Stats(){[ordered]@{moves=0;firstRoachCombo=$null;betaPlayed=0;omegaPlayed=0;betaCreated=0;omegaCreated=0}}
function DrawAction([float[]]$logits,[Random]$rng){
  $mx=($logits|Measure-Object -Maximum).Maximum;$mass=0.0
  $cum=@(foreach($v in $logits){if(![float]::IsFinite($v)){throw 'nonfinite policy'};$mass += [Math]::Exp([double]$v-$mx);$mass})
  $u=$rng.NextDouble()*$mass;$idx=0;while($idx -lt $cum.Count-1 -and $cum[$idx] -le $u){$idx++};$idx
}
$makeState=$pool.GetType().GetMethods($flags).Where({$_.Name -eq 'CreateBattleState' -and $_.GetParameters().Count -eq 4})[0]
$runnerCtor=$asm.GetType('ShadowverseFan.KernelV3.Battle.MatchRunner',$true).GetConstructors()[0]
foreach($deckOrder in 0,1){foreach($first in 0,1){foreach($candidateSeat in 0,1){
  $s=$makeState.Invoke($pool,@($seed,$view,$false,$false))
  $r=$runnerCtor.Invoke(@($s,$null))
  $r.StartWithProfiles($first,$d[$deckOrder].Deck,$d[$deckOrder].Profile,$d[1-$deckOrder].Deck,$d[1-$deckOrder].Profile)
  $rng=@([Random]::new($seed -bxor 1562217),[Random]::new($seed -bxor 7053947))
  $models=@($baseNet,$baseNet);$models[$candidateSeat]=$newNet
  $stats=@((Stats),(Stats));$n=0;$prompts=0
  while($r.Phase.ToString() -ne 'Finished'){
    if($n+$prompts -ge 900 -or $r.Vm.Status.ToString() -eq 'Faulted' -or $s.UnresolvedSpawnCount -ne 0){throw 'incomplete game'}
    $choice=$r.PendingChoice
    if($null -ne $choice){
      $prompts++;$ids=[int[]]@($choice.Candidates|Select-Object -Unique);$chooser=$rng[[int]$r.ActivePlayer]
      for($i=$ids.Length-1;$i -gt 0;$i--){$j=$chooser.Next(0,$i+1);$ids[$i],$ids[$j]=$ids[$j],$ids[$i]}
      $cnt=$chooser.Next([int]$choice.MinSelect,1+[Math]::Min([int]$choice.MaxSelect,$ids.Length))
      $picked=[int[]]@($ids|Select-Object -First $cnt)
      if(!$r.SubmitChoice($choice.ChoiceId,$picked)){throw 'prompt choice rejected'};continue
    }
    if($r.Phase.ToString() -eq 'Mulligan'){$r.ConfirmMulligan();continue}
    if($r.Phase.ToString() -ne 'Playing' -or $r.IsWaitingForInput){throw 'unknown phase'}
    $owner=[int]$r.ActivePlayer;$actions=$actionsFn.Invoke($null,@($r))
    $obs=$encFn.Invoke($enc,@($r,$actions.PSObject.BaseObject,$owner,$null,$null))
    ProjectStrict $obs
    $logits=$evalFn.Invoke($models[$owner],@($obs)).PolicyLogits
    if($logits.Length -lt 1 -or $logits.Length -ne $actions.Count -or $obs.ActionCount -ne $actions.Count){throw 'candidate action catalog mismatch'}
    $ix=DrawAction $logits $rng[$owner]
    if(!$obs.LegalActionMask[$ix]){throw 'sampled illegal action'}
    $chosen=$actions[$ix];$k=$chosen.Kind.ToString();$p=$stats[$owner];$p.moves++;$before=-1
    if($k -eq 'PlayCard'){
      $cid=$chosen.Subject.Def.CardId
      if($cid -eq 10113140 -and $null -eq $p.firstRoachCombo){$p.firstRoachCombo=$s.ReadCounter($owner,$s.Schema.Counter('combo'))}
      if($cid -eq 90073120){$p.betaPlayed++};if($cid -eq 90074110){$p.omegaPlayed++}
    }elseif($k -eq 'FuseCards'){$before=$chosen.Subject.Def.CardId}
    if(!$r.Execute($chosen) -or $r.Vm.Status.ToString() -eq 'Faulted' -or $s.UnresolvedSpawnCount -ne 0){throw 'engine rejected selected action'}
    if($before -ne -1 -and $before -ne $chosen.Subject.Def.CardId){
      if($chosen.Subject.Def.CardId -eq 90073120){$p.betaCreated++};if($chosen.Subject.Def.CardId -eq 90074110){$p.omegaCreated++}
    }
    $n++
  }
  $winner=[int]$r.Winner()
  if($winner -notin 0,1,-2 -or $winner -ne $s.Winner()){throw 'inconsistent outcome'}
  [ordered]@{schema='reshadow-v6-independent-zero/v1';seatSwap=$candidateSeat;first=$first;deckOrder=$deckOrder;seed=$seed;candidateSha=$CandidateSha.ToLowerInvariant();opponentSha=$baseRnetSha;decks=@($d[$deckOrder].Deck.Name,$d[1-$deckOrder].Deck.Name);winner=$winner;stats=$stats;modelSimulations=0;promptRule='uniform-continued';mulliganRule='nominal-confirm';nonTraining=$true}|ConvertTo-Json -Compress -Depth 8
}}}
}finally{
 $proc.ProcessorAffinity=$aff
 if($baseNet){$baseNet.Dispose()};if($newNet){$newNet.Dispose()}
 [Environment]::CurrentDirectory=$old
}