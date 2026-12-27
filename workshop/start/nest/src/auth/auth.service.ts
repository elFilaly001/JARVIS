import {
  ConflictException,
  HttpException,
  HttpStatus,
  Injectable,
  UnauthorizedException,
} from '@nestjs/common';
import { createHash, randomBytes } from 'node:crypto';
import { PrismaService } from '../prisma/prisma.service';
import { LoginDto } from './dto/login.dto';
import { RegisterDto } from './dto/register.dto';
import { hashPassword, samePassword } from './password';

/** Only the database knows who is an admin (make-admin.mjs). No route can change it. */
export type Role = 'user' | 'admin';

/** What the rest of the program may know about somebody. Never the password. */
export type Account = { id: string; email: string; name: string; role: Role };

export const STAYS = 14 * 24 * 60 * 60 * 1000; // two weeks
const WAIT = 15 * 60 * 1000; // after ten wrong passwords for one address
const PUBLIC = { id: true, email: true, name: true, role: true } as const;
const hash = (token: string) => createHash('sha256').update(token).digest('hex');

@Injectable()
export class AuthService {
  private readonly wrong = new Map<string, number[]>(); // when a wrong password was given, by address

  constructor(private readonly prisma: PrismaService) {}

  async register(dto: RegisterDto): Promise<{ user: Account; token: string }> {
    const password = await hashPassword(dto.password);
    let user: Account;
    try {
      user = await this.prisma.user.create({
        data: { email: dto.email, name: dto.name, password },
        select: PUBLIC,
      });
    } catch (error) {
      if ((error as { code?: string }).code === 'P2002') {
        throw new ConflictException('This email address already has an account.');
      }
      throw error;
    }
    return { user, token: await this.open(user.id) };
  }

  async login(dto: LoginDto): Promise<{ user: Account; token: string }> {
    const now = Date.now();
    for (const [email, times] of this.wrong) {
      if (times.every((t) => now - t > WAIT)) this.wrong.delete(email);
    }
    const tries = (this.wrong.get(dto.email) ?? []).filter((t) => now - t < WAIT);
    if (tries.length >= 10) {
      throw new HttpException('Too many tries. Wait a quarter of an hour.', HttpStatus.TOO_MANY_REQUESTS);
    }
    this.wrong.set(dto.email, [...tries, now]); // counted before the slow part, so many at once don't slip through
    const found = await this.prisma.user.findUnique({ where: { email: dto.email } });
    if (!(await samePassword(dto.password, found?.password)) || !found) {
      throw new UnauthorizedException('This email address and password do not belong together.');
    }
    this.wrong.delete(dto.email);
    return {
      user: { id: found.id, email: found.email, name: found.name, role: found.role },
      token: await this.open(found.id),
    };
  }

  async logout(token: string): Promise<void> {
    if (token) await this.prisma.session.deleteMany({ where: { tokenHash: hash(token) } });
  }

  /** Whose token this is, or null. */
  async whoIs(token: string): Promise<Account | null> {
    if (!token) return null;
    const session = await this.prisma.session.findUnique({
      where: { tokenHash: hash(token) },
      select: { endsAt: true, user: { select: PUBLIC } },
    });
    return session && session.endsAt > new Date() ? session.user : null;
  }

  private async open(userId: string): Promise<string> {
    const token = randomBytes(32).toString('hex');
    await this.prisma.session.deleteMany({ where: { userId, endsAt: { lt: new Date() } } });
    await this.prisma.session.create({
      data: { tokenHash: hash(token), userId, endsAt: new Date(Date.now() + STAYS) },
    });
    return token;
  }
}
