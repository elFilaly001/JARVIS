import { ConflictException, Injectable, NotFoundException } from '@nestjs/common';
import { PrismaService } from '../prisma.service';

@Injectable()
export class LoansService {
  constructor(private readonly prisma: PrismaService) {}

  findAll(copyId: string) {
    return this.prisma.loan.findMany({ where: { copyId } });
  }

  async late() {
    const loans = await this.prisma.loan.findMany({ where: { returnedAt: null }, include: { member: true } });
    return loans.map((loan) => ({ id: loan.id, name: loan.member.fullName }));
  }

  async findOne(id: string) {
    const loan = await this.prisma.loan.findUnique({ where: { id } });
    if (!loan) throw new NotFoundException('Loan not found');
    return loan;
  }

  async giveBack(id: string) {
    const loan = await this.findOne(id);
    if (loan.returnedAt) throw new ConflictException('This loan was returned already');
    return this.prisma.loan.update({ where: { id }, data: { returnedAt: new Date() } });
  }
}
