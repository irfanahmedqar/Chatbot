# Pull all agent LLM models for Ollama (run once before evaluation)
$models = @(
    "qwen2.5:7b-instruct",
    "mistral:7b-instruct-v0.3",
    "llama3.1:8b-instruct"
)
foreach ($m in $models) {
    Write-Host "Pulling $m ..."
    ollama pull $m
}
Write-Host "Done. Embeddings (BGE/E5) load via sentence-transformers on first API call."
