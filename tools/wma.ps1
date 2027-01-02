# Turns wave files into Windows Media Audio with the encoder that is part of Windows. wma.ps1 <in.wav> <out.wma> ...
# 44100 and 128000 bits a second unless WMA_RATE and WMA_BITS say something else.
$rate = if ($env:WMA_RATE) { [int]$env:WMA_RATE } else { 44100 }; $bits = if ($env:WMA_BITS) { [int]$env:WMA_BITS } else { 128000 }
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
[void][Windows.Media.Transcoding.MediaTranscoder, Windows.Media, ContentType = WindowsRuntime]
[void][Windows.Media.MediaProperties.MediaEncodingProfile, Windows.Media, ContentType = WindowsRuntime]
$all = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' }
$value = ($all | Where-Object { $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
$steps = ($all | Where-Object { $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncActionWithProgress`1' })[0]
function Wait-Value($op, $type) { $t = $value.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(); $t.Result }
for ($i = 0; $i -lt $args.Count; $i += 2) {
    $from = Wait-Value ([Windows.Storage.StorageFile]::GetFileFromPathAsync($args[$i])) ([Windows.Storage.StorageFile])
    $dir = Wait-Value ([Windows.Storage.StorageFolder]::GetFolderFromPathAsync((Split-Path $args[$i + 1]))) ([Windows.Storage.StorageFolder])
    $to = Wait-Value ($dir.CreateFileAsync((Split-Path $args[$i + 1] -Leaf), [Windows.Storage.CreationCollisionOption]::ReplaceExisting)) ([Windows.Storage.StorageFile])
    $how = [Windows.Media.MediaProperties.MediaEncodingProfile]::CreateWma([Windows.Media.MediaProperties.AudioEncodingQuality]::Medium)
    $how.Audio.Subtype = 'WMA8'; $how.Audio.SampleRate = $rate; $how.Audio.ChannelCount = 2; $how.Audio.Bitrate = $bits
    $ready = Wait-Value ([Windows.Media.Transcoding.MediaTranscoder]::new().PrepareFileTranscodeAsync($from, $to, $how)) ([Windows.Media.Transcoding.PrepareTranscodeResult])
    if (-not $ready.CanTranscode) { throw "cannot encode: $($ready.FailureReason)" }
    $steps.MakeGenericMethod([double]).Invoke($null, @($ready.TranscodeAsync())).Wait()
}
