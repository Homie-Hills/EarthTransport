# Ordered by longest matching trial marker. Preserve earlier server fingerprints.
param([Parameter(Mandatory)][string]$Profile)
foreach($entry in (Get-Content "$PSScriptRoot/builds.json" -Raw | ConvertFrom-Json)) {
    if($Profile.Contains($entry[0])){return $entry[1]}
}
throw "Unknown international profile $Profile"
