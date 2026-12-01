#!/bin/sh
set -eu

cd /app

echo "RSA kulcs ellenorzese..."

mkdir -p .ssh

if [ ! -s .ssh/private_key.pem ]; then
    echo "RSA kulcs generalasa..."
    openssl genpkey \
        -algorithm RSA \
        -out .ssh/private_key.pem \
        -pkeyopt rsa_keygen_bits:2048
fi

chmod 600 .ssh/private_key.pem

echo "Adatbazis-migraciok futtatasa..."
flask db upgrade

echo "Kezdeti adatok ellenorzese..."
python seed_data.py

echo "Backend inditasa..."
exec flask run --host=0.0.0.0 --port=5000
