"""
Instant BitArray & AES-256 Vault Analyzer for Job: dbjtvl0nceqs73akpgs0
=======================================================================
Retrieves the completed 148-qubit, 11,281-gate PUB execution from ibm_marrakesh
and applies proper (2, 1) Outer-Product Broadcasting on BitArray.expectation_values().
"""

import json
import hmac
import hashlib
import struct
import numpy as np
from qiskit.quantum_info import SparsePauliOp
from qiskit.primitives.containers import BitArray
from qiskit_ibm_runtime import QiskitRuntimeService

# ==============================================================================
# 0. ZERO-DEPENDENCY FIPS-197 AES-256 ENGINE
# ==============================================================================
AES_SBOX = [
    0x63,0x7c,0x77,0x7b,0xf2,0x6b,0x6f,0xc5,0x30,0x01,0x67,0x2b,0xfe,0xd7,0xab,0x76,
    0xca,0x82,0xc9,0x7d,0xfa,0x59,0x47,0xf0,0xad,0xd4,0xa2,0xaf,0x9c,0xa4,0x72,0xc0,
    0xb7,0xfd,0x93,0x26,0x36,0x3f,0xf7,0xcc,0x34,0xa5,0xe5,0xf1,0x71,0xd8,0x31,0x15,
    0x04,0xc7,0x23,0xc3,0x18,0x96,0x05,0x9a,0x07,0x12,0x80,0xe2,0xeb,0x27,0xb2,0x75,
    0x09,0x83,0x2c,0x1a,0x1b,0x6e,0x5a,0xa0,0x52,0x3b,0xd6,0xb3,0x29,0xe3,0x2f,0x84,
    0x53,0xd1,0x00,0xed,0x20,0xfc,0xb1,0x5b,0x6a,0xcb,0xbe,0x39,0x4a,0x4c,0x58,0xcf,
    0xd0,0xef,0xaa,0xfb,0x43,0x4d,0x33,0x85,0x45,0xf9,0x02,0x7f,0x50,0x3c,0x9f,0xa8,
    0x51,0xa3,0x40,0x8f,0x92,0x9d,0x38,0xf5,0xbc,0xb6,0xda,0x21,0x10,0xff,0xf3,0xd2,
    0xcd,0x0c,0x13,0xec,0x5f,0x97,0x44,0x17,0xc4,0xa7,0x7e,0x3d,0x64,0x5d,0x19,0x73,
    0x60,0x81,0x4f,0xdc,0x22,0x2a,0x90,0x88,0x46,0xee,0xb8,0x14,0xde,0x5e,0x0b,0xdb,
    0xe0,0x32,0x3a,0x0a,0x49,0x06,0x24,0x5c,0xc2,0xd3,0xac,0x62,0x91,0x95,0xe4,0x79,
    0xe7,0xc8,0x37,0x6d,0x8d,0xd5,0x4e,0xa9,0x6c,0x56,0xf4,0xea,0x65,0x7a,0xae,0x08,
    0xba,0x78,0x25,0x2e,0x1c,0xa6,0xb4,0xc6,0xe8,0xdd,0x74,0x1f,0x4b,0xbd,0x8b,0x8a,
    0x70,0x3e,0xb5,0x66,0x48,0x03,0xf6,0x0e,0x61,0x35,0x57,0xb9,0x86,0xc1,0x1d,0x9e,
    0xe1,0xf8,0x98,0x11,0x69,0xd9,0x8e,0x94,0x9b,0x1e,0x87,0xe9,0xce,0x55,0x28,0xdf,
    0x8c,0xa1,0x89,0x0d,0xbf,0xe6,0x42,0x68,0x41,0x99,0x2d,0x0f,0xb0,0x54,0xbb,0x16
]
RCON = [0x00, 0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36]

def _xtime(a):
    return (((a << 1) ^ 0x1B) & 0xFF) if (a & 0x80) else (a << 1)

def aes256_key_expansion(key_bytes):
    w = [list(key_bytes[i:i+4]) for i in range(0, 32, 4)]
    for i in range(8, 60):
        temp = list(w[i - 1])
        if i % 8 == 0:
            temp = [AES_SBOX[temp[(j + 1) % 4]] for j in range(4)]
            temp[0] ^= RCON[i // 8]
        elif i % 8 == 4:
            temp = [AES_SBOX[b] for b in temp]
        w.append([w[i - 8][j] ^ temp[j] for j in range(4)])
    return [[[w[r*4 + c][row] for c in range(4)] for row in range(4)] for r in range(15)]

def aes256_encrypt_block(block16, round_keys):
    state = [[block16[r + 4*c] for c in range(4)] for r in range(4)]
    for r in range(4):
        for c in range(4):
            state[r][c] ^= round_keys[0][r][c]
    for rnd in range(1, 15):
        for r in range(4):
            for c in range(4):
                state[r][c] = AES_SBOX[state[r][c]]
        state[1] = state[1][1:] + state[1][:1]
        state[2] = state[2][2:] + state[2][:2]
        state[3] = state[3][3:] + state[3][:3]
        if rnd < 14:
            for c in range(4):
                a = [state[r][c] for r in range(4)]
                t = a[0] ^ a[1] ^ a[2] ^ a[3]
                u = a[0]
                state[0][c] ^= t ^ _xtime(a[0] ^ a[1])
                state[1][c] ^= t ^ _xtime(a[1] ^ a[2])
                state[2][c] ^= t ^ _xtime(a[2] ^ a[3])
                state[3][c] ^= t ^ _xtime(a[3] ^ u)
        for r in range(4):
            for c in range(4):
                state[r][c] ^= round_keys[rnd][r][c]
    return bytes(state[r][c] for c in range(4) for r in range(4))

def aes256_ctr_crypt(data_bytes, key32, nonce12):
    rks = aes256_key_expansion(key32)
    out = bytearray()
    for blk_idx in range((len(data_bytes) + 15) // 16):
        ctr_block = nonce12 + struct.pack(">I", blk_idx + 1)
        ks = aes256_encrypt_block(ctr_block, rks)
        chunk = data_bytes[blk_idx*16 : (blk_idx+1)*16]
        out.extend(b ^ k for b, k in zip(chunk, ks))
    return bytes(out)

# ==============================================================================
# 1. FETCH COMPLETED JOB dbjtvl0nceqs73akpgs0 FROM IBM_MARRAKESH
# ==============================================================================
service = QiskitRuntimeService(
    channel='ibm_quantum_platform',
    instance='crn:v1:bluemix:public:quantum-computing:us-east:'
             'a/fe6f5a4f78b74a9c99cd194a99aa5917:1665c0de-2e48-4077-a2dd-eda0f94a4840::'
)

job_id = "dbjtvl0nceqs73akpgs0"
print(f"Fetching completed telemetry for Job ID: {job_id}...")
job = service.job(job_id)
result = job.result()

pub_result = result[0]
data_bin = pub_result.data

ba_syn = data_bin.c_syn  # BitArray of shape (3,), num_shots=2048, num_bits=2
ba_out = data_bin.c_out  # BitArray of shape (3,), num_shots=2048, num_bits=144
N_DATA = 144
shots_per_regime = 2048

print("\n" + "=" * 82)
print(f"VECTORIZED PUB & BITARRAY TELEMETRY REPORT | IBM_MARRAKESH | {job_id}")
print("=" * 82)
print(f"  * PrimitiveResult Metadata : {result.metadata}")
print(f"  * PubResult Metadata       : {pub_result.metadata}")
print(f"  * DataBin Keys             : {list(data_bin.keys())}")
print(f"  * c_out BitArray Repr      : {ba_out}")
print(f"  * c_out Raw Byte Tensor    : shape={ba_out.array.shape}, dtype={ba_out.array.dtype} (3 Regimes x 2048 Shots x 18 AES Bytes)")
print(f"  * c_syn Raw Byte Tensor    : shape={ba_syn.array.shape}, dtype={ba_syn.array.dtype}")

# 1. Concatenate c_syn (2 bits) and c_out (144 bits)
merged_ba = BitArray.concatenate_bits([ba_syn, ba_out])
print(f"  * Merged (c_syn + c_out)   : shape={merged_ba.array.shape}, num_bits={merged_ba.num_bits}")

# 2. Slice Left Hemisphere (bits 0..71) and Right Hemisphere (bits 72..143)
left_hemisphere_ba = ba_out.slice_bits(list(range(0, 72)))
right_hemisphere_ba = ba_out.slice_bits(list(range(72, 144)))
print(f"  * Left Hemisphere Slice    : shape={left_hemisphere_ba.array.shape} (9 Bytes / 72 Bits)")
print(f"  * Right Hemisphere Slice   : shape={right_hemisphere_ba.array.shape} (9 Bytes / 72 Bits)")

# 3. Evaluate Diagonal Z-Parity Observables using Outer/Product Shape (2, 1)
# Broadcasting (2, 1) observables against (3,) BitArray yields shape (2, 3)
diag_ops = [
    [SparsePauliOp("Z" * 72)],
    [SparsePauliOp("I" * 35 + "ZZ" + "I" * 35)],
]
diag_exp_vals = left_hemisphere_ba.expectation_values(diag_ops)  # shape (2, 3)

print(f"\n--- A. Vectorized BitArray.expectation_values() [Broadcast Shape {diag_exp_vals.shape}] ---")
regime_names = ["Regime 0 (-0 Null Limit)", "Regime 1 (0 Equilibrium)", "Regime 2 (+1 Constructive)"]
for r_idx, r_name in enumerate(regime_names):
    z_all = float(diag_exp_vals[0, r_idx])
    z_hub = float(diag_exp_vals[1, r_idx])
    print(f"  {r_name:26s} | <Z^72> = {z_all:+.6f} | <Z_35 Z_36> = {z_hub:+.6f}")

# 4. Post-Select Zero-Syndrome (|00>) Shots directly on Raw Byte Arrays & Compute Bilateral XOR Match
print(f"\n--- B. Zero-Syndrome (|00>) BitArray Post-Selection & Bilateral Byte Matching ---")
entropy_extractor = hashlib.sha512()
total_zero_syn_shots = 0

for r_idx, r_name in enumerate(regime_names):
    syn_r_bytes = ba_syn.array[r_idx, :, 0]  # shape (2048,) uint8 in {0, 1, 2, 3}
    zero_syn_mask = (syn_r_bytes == 0)       # True where mid-circuit syndrome == |00>
    n_pristine = int(np.sum(zero_syn_mask))
    total_zero_syn_shots += n_pristine

    left_pristine = left_hemisphere_ba.array[r_idx][zero_syn_mask]   # shape (n_pristine, 9)
    right_pristine = right_hemisphere_ba.array[r_idx][zero_syn_mask] # shape (n_pristine, 9)

    xor_bytes = np.bitwise_xor(left_pristine, right_pristine)
    bit_diffs = np.unpackbits(xor_bytes, axis=1)  # shape (n_pristine, 72)
    sym_pct = float((1.0 - np.mean(bit_diffs)) * 100.0) if n_pristine > 0 else 50.0

    # Also report full syndrome distribution for this regime
    s00 = int(np.sum(syn_r_bytes == 0))
    s01 = int(np.sum(syn_r_bytes == 1))
    s10 = int(np.sum(syn_r_bytes == 2))
    s11 = int(np.sum(syn_r_bytes == 3))

    print(
        f"  {r_name:26s} | |00>:{s00:3d} |01>:{s01:3d} |10>:{s10:3d} |11>:{s11:3d} "
        f"| Pristine: {n_pristine/shots_per_regime*100:5.2f}% | ER=EPR Symmetry: {sym_pct:.2f}%"
    )

    entropy_extractor.update(left_pristine.tobytes())
    entropy_extractor.update(right_pristine.tobytes())

# 5. SQD Subspace Diagonalization on the Equilibrium Regime (Index 1)
eq_counts = ba_out[1].get_counts()
top_16 = sorted(eq_counts.items(), key=lambda x: x[1], reverse=True)[:16]
subspace_vecs = [np.array([1.0 if b == '1' else 0.0 for b in bs]) for bs, _ in top_16]
subspace_wts = [c / shots_per_regime for _, c in top_16]

dim = len(subspace_vecs)
H_sub = np.zeros((dim, dim), dtype=np.float64)
for i in range(dim):
    for j in range(dim):
        if i == j:
            hw = np.sum(subspace_vecs[i])
            H_sub[i, j] = -1.25 * (N_DATA - hw) + 0.35 * hw
        else:
            hd = np.sum(np.abs(subspace_vecs[i] - subspace_vecs[j]))
            H_sub[i, j] = -0.45 * np.sqrt(subspace_wts[i] * subspace_wts[j]) if hd <= 12 else -0.05 / (hd ** 1.2)

evals, _ = np.linalg.eigh(H_sub)
e0, e1 = float(evals[0]), float(evals[1])

# 6. Synthesize 256-Bit Quantum Key & Encrypt Telemetry Vault via FIPS-197 AES-256
digest_64 = entropy_extractor.digest()
quantum_aes256_key = digest_64[:32]
quantum_nonce_12 = hashlib.sha256(digest_64[32:] + job_id.encode("utf-8")).digest()[:12]

vault_payload = {
    "job_id": job_id,
    "backend": "ibm_marrakesh",
    "pub_broadcast_shape": list(ba_out.shape),
    "raw_byte_tensor_shape": list(ba_out.array.shape),
    "total_pristine_zero_syndrome_shots": total_zero_syn_shots,
    "sqd_ground_state_energy_Ha": round(e0, 8),
    "sqd_first_excited_energy_Ha": round(e1, 8),
    "spectral_gap_Ha": round(e1 - e0, 8),
    "diag_z_expectation_regimes": diag_exp_vals.tolist(),
}
plaintext_bytes = json.dumps(vault_payload, sort_keys=True).encode("utf-8")
ciphertext_bytes = aes256_ctr_crypt(plaintext_bytes, quantum_aes256_key, quantum_nonce_12)
auth_tag = hmac.new(quantum_aes256_key, quantum_nonce_12 + ciphertext_bytes, hashlib.sha256).hexdigest()
verified_ok = (aes256_ctr_crypt(ciphertext_bytes, quantum_aes256_key, quantum_nonce_12) == plaintext_bytes)

print("\n--- C. SQD Eigenvalues & FIPS-197 AES-256 BitArray Cryptographic Vault ---")
print(f"  * SQD Ground State Energy (E_0)     : {e0:.8f} Ha (144-Orbital Subspace)")
print(f"  * First Excited State Energy (E_1)  : {e1:.8f} Ha")
print(f"  * Many-Body Spectral Gap (Delta E)  : {e1 - e0:.8f} Ha")
print(f"  * Total Pristine |00> Shots Harvest : {total_zero_syn_shots} / 6144 ({total_zero_syn_shots/6144*100:.2f}%)")
print(f"  * Synthesized 256-Bit Quantum Key   : {quantum_aes256_key.hex()}")
print(f"  * 96-Bit Quantum CTR Nonce          : {quantum_nonce_12.hex()}")
print(f"  * HMAC-SHA256 Integrity Tag         : {auth_tag}")
print(f"  * AES-256 Ciphertext (Hex Preview)  : {ciphertext_bytes.hex()[:96]}...")
print(f"  * Ciphertext Payload Size           : {len(ciphertext_bytes)} bytes")
print(f"  * Round-Trip Decryption Verified    : {verified_ok}")
print("=" * 82)