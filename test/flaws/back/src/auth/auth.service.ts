import { Injectable, UnauthorizedException } from '@nestjs/common';
import { JwtService } from '@nestjs/jwt';
import * as argon2 from 'argon2';
import { PrismaService } from '../prisma.service';

@Injectable()
export class AuthService {
  constructor(
    private readonly prisma: PrismaService,
    private readonly jwt: JwtService,
  ) {}

  async login(email: string, password: string) {
    const member = await this.prisma.member.findUnique({ where: { email: email.trim().toLowerCase() } });
    const right = member !== null && (await argon2.verify(member.passwordHash, password));
    if (!right) throw new UnauthorizedException('Wrong email or password');
    return { token: await this.jwt.signAsync({ sub: member.id }, { expiresIn: '1h' }), name: member.name };
  }
}
