from passlib.context import CryptContext
ctx = CryptContext(schemes=['bcrypt'], deprecated='auto')
try:
    print("Does it match?", ctx.verify('password123', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMlVA2cRLJzqGW3LbVOZGtCgRe'))
except Exception as e:
    print("Error:", e)
