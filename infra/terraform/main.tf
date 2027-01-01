terraform {
  required_providers {
    docker = { source = "kreuzwerker/docker", version = "~> 3.0" }
  }
}

provider "docker" {}

resource "docker_volume" "ollama" {
  name = "ollama"
}

resource "docker_image" "ollama" {
  name         = "ollama/ollama:latest"
  keep_locally = true
}

resource "docker_container" "ollama" {
  name    = "ollama"
  image   = docker_image.ollama.image_id
  restart = "unless-stopped"

  ports {
    internal = 11434
    external = 11434
    ip       = "127.0.0.1"
  }

  volumes {
    volume_name    = docker_volume.ollama.name
    container_path = "/root/.ollama"
  }
}
