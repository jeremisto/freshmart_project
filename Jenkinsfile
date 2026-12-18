pipeline {
    agent any
    options { timestamps() }
    stages {
        stage('Checkout') {
            steps { checkout scm }
        }
        stage('Build images') {
            steps { bat 'docker compose build' }
        }
        stage('Unit and integration tests') {
            steps { bat 'docker compose --profile test run --build --rm tests' }
        }
        stage('SAST - Bandit') {
            steps { bat 'docker run --rm -v "%CD%:/src" -w /src python:3.11-slim sh -c "pip install -q bandit && bandit -r backend/app.py -ll"' }
        }
        stage('Deploy') {
            when { branch 'main' }
            steps {
                bat 'docker compose up -d'
            }
        }
    }
    post {
        always { bat 'docker compose ps' }
    }
}
