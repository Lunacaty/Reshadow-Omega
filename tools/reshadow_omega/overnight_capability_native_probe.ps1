#requires -version 7.4
param([Parameter(Mandatory)][string]$Candidate,[Parameter(Mandatory)][string]$CandidateSha)
$ErrorActionPreference='Stop'
$repo=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$dll=Join-Path $repo '_re/astra_overnight_capability_20261210/bin/Release/net10.0/OvernightCapability.dll'
if((Get-FileHash -LiteralPath $dll).Hash -ine 'a0d628e8e24f1ff28d25a4a8494f7801a02337215373f8bafa5e77321b861bef'){throw 'wrong capability implementation'}
$lease=(Resolve-Path -LiteralPath $Candidate).Path
if((Get-FileHash -LiteralPath $lease).Hash -ine $CandidateSha){throw 'candidate pin'}
$a=[Reflection.Assembly]::LoadFrom($dll);$flags=[Reflection.BindingFlags]'Public,NonPublic,Instance'
$t=$a.GetType('ShadowverseFan.DeckSearch.Omega.NativeSimdInferencer',$true)
$ctor=$t.GetConstructors($flags).Where({$_.GetParameters().Count -eq 2})[0]
$n=$ctor.Invoke(@($lease,$null))
try{
 if($n.NumCards -ne 293){throw 'wrong native card count'}
 $o=$a.GetType('ShadowverseFan.DeckSearch.Omega.EncodedObservation',$true)
 $argsO=[object[]]::new(13);$ci=[short[]]::new(64);$pd=[bool[]]::new(64);$fe=[float[]]::new(3584)
 for($i=0;$i -lt 64;$i++){$ci[$i]=-1;$pd[$i]=($i -ge 3)};$fe[0]=1;$fe[56]=2;$fe[112]=3
 $argsO[0]=$ci;$argsO[1]=$pd;$argsO[2]=$fe;$argsO[3]=[byte[]]::new(293);$argsO[4]=[byte[]]::new(293);$argsO[5]=[byte]0;$argsO[6]=[int]1
 $argsO[7]=[byte[]]::new(1);$argsO[8]=[byte[]]::new(1);$argsO[9]=[byte[]]::new(1);$argsO[10]=[float[]]::new(28);$argsO[11]=[bool[]]@(1);$argsO[12]=$null
 # Handle the same native constructor as the application; 13 incl optional posterior.
 $oc=$o.GetConstructors($flags).Where({$_.GetParameters().Count -eq 13})[0];$ob=$oc.Invoke([object[]]$argsO[0..12])
 $eval=$t.GetMethods($flags).Where({$_.Name -eq 'Evaluate' -and $_.GetParameters().Count -eq 1})[0]
 $pred=$eval.Invoke($n,@($ob.PSObject.BaseObject))
 if($pred.PolicyLogits.Length -ne 1 -or ![float]::IsFinite([float]$pred.PolicyLogits[0]) -or ![float]::IsFinite([float]$pred.WinScore)){throw 'bad native action/value output'}
 [ordered]@{schema='fighter-capability-native-zero-game/v1';noGames=$true;seed=$null;candidate=$CandidateSha.ToLowerInvariant();cards=$n.NumCards;backend=$n.BackendName;finiteSyntheticActionValue=$true}|ConvertTo-Json -Compress
}finally{$n.Dispose()}
