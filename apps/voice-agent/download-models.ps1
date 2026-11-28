$ErrorActionPreference = "Stop"
New-Item -ItemType Directory -Force -Path "$PSScriptRoot\models" | Out-Null

$voices = @(
    @{ Name = "English"; Base = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/en/en_US/lessac/medium/en_US-lessac-medium" },
    @{ Name = "Hindi"; Base = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/hi/hi_IN/priyanka/medium/hi_IN-priyanka-medium" }
)

foreach ($voice in $voices) {
    foreach ($extension in @(".onnx", ".onnx.json")) {
        $url = $voice.Base + $extension
        $name = [System.IO.Path]::GetFileName($url)
        Invoke-WebRequest -Uri $url -OutFile "$PSScriptRoot\models\$name"
    }
}
