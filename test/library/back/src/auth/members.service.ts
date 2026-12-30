import { Injectable } from '@nestjs/common';
import { MailService } from './mail.service';
import { PrismaService } from '../prisma.service';

@Injectable()
export class MembersService {
  constructor(
    private readonly prisma: PrismaService,
    private readonly mail: MailService,
  ) {}

  async login(dto: { email: string; password: string }) {
    return this.prisma.member.findFirst({ where: { email: dto.email } });
  }

  async profile(id: string) {
    return this.prisma.member.findUnique({ where: { id } });
  }

  async invite(dto: { fullName: string; email: string }) {
    const member = await this.prisma.member.create({ data: dto });
    await this.mail.sendInvitation(member.email);
    return member;
  }
}
