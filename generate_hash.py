from passlib.context import CryptContext
ctx = CryptContext(schemes=['bcrypt'], deprecated='auto')

# Generate the hash
pwd = "password123"
hashed = ctx.hash(pwd)

# Verify it specifically
assert ctx.verify(pwd, hashed), "Hash verification failed!"

print("VALID HASH:")
print(hashed)
