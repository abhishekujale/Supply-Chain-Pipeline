FROM jenkins/jenkins:lts-jdk21
COPY --from=docker:29-cli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=docker:29-cli /usr/local/libexec/docker/cli-plugins/docker-buildx /usr/local/libexec/docker/cli-plugins/docker-buildx
COPY --from=aquasec/trivy:0.77.0 /usr/local/bin/trivy /usr/local/bin/trivy
