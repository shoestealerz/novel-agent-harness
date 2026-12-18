import { crc32, deflateSync } from "node:zlib"

function chunk(type: string, data = Buffer.alloc(0)) {
  const bytes = Buffer.alloc(data.length + 12)
  bytes.writeUInt32BE(data.length)
  bytes.write(type, 4)
  data.copy(bytes, 8)
  bytes.writeUInt32BE(crc32(bytes.subarray(4, -4)), bytes.length - 4)
  return bytes
}

// Oversized dimensions and exactly 5 MiB of base64, generated only when a test needs it.
export function largePng() {
  const width = 2500
  const height = 390
  const header = Buffer.alloc(13)
  header.writeUInt32BE(width)
  header.writeUInt32BE(height, 4)
  header[8] = 8
  header[9] = 6 // RGBA
  const row = Buffer.alloc(1 + 4 * width, 255)
  row[0] = 0 // No scanline filter
  const pixels = deflateSync(Buffer.concat(Array(height).fill(row)), { level: 0 })
  const parts = [Buffer.from("89504e470d0a1a0a", "hex"), chunk("IHDR", header), chunk("IDAT", pixels)]
  // A private ancillary chunk absorbs variation in zlib framing. Reserve both remaining chunk headers and CRCs.
  const padding = (5 * 1024 * 1024 * 3) / 4 - 24 - parts.reduce((size, part) => size + part.length, 0)
  return Buffer.concat([...parts, chunk("paDd", Buffer.alloc(padding)), chunk("IEND")])
}
