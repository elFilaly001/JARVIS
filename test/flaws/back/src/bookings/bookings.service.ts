import { ConflictException, Injectable, NotFoundException } from '@nestjs/common';
import { PrismaService } from '../prisma.service';

const HOUR = 60 * 60 * 1000;

@Injectable()
export class BookingsService {
  constructor(private readonly prisma: PrismaService) {}

  mine(memberId: string) {
    return this.prisma.booking.findMany({
      where: { memberId },
      include: { gymClass: true },
      orderBy: { gymClass: { startsAt: 'asc' } },
    });
  }

  // One booking costs one credit. The row of the class is locked, so that two members can't take the last place.
  async book(memberId: string, classId: string) {
    try {
      return await this.prisma.$transaction(async (tx) => {
        await tx.$queryRaw`SELECT id FROM "GymClass" WHERE id = ${classId} FOR UPDATE`;
        const gymClass = await tx.gymClass.findUnique({
          where: { id: classId },
          include: { _count: { select: { bookings: true } } },
        });
        if (!gymClass) throw new NotFoundException('This class does not exist');
        if (gymClass.startsAt <= new Date()) throw new ConflictException('This class has begun already');
        if (gymClass._count.bookings >= gymClass.places) throw new ConflictException('This class is full');

        const paid = await tx.member.updateMany({
          where: { id: memberId, credits: { gt: 0 } },
          data: { credits: { decrement: 1 } },
        });
        if (paid.count === 0) throw new ConflictException('You have no credits left');
        return tx.booking.create({ data: { memberId, classId } });
      });
    } catch (error: any) {
      if (error?.code === 'P2002') throw new ConflictException('You are in this class already');
      throw error;
    }
  }

  // Until two hours before the class begins the credit comes back; after that the place is free again, but the credit is gone.
  async cancel(memberId: string, id: string) {
    const booking = await this.prisma.booking.findFirst({ where: { id, memberId }, include: { gymClass: true } });
    if (!booking) throw new NotFoundException('Booking not found');
    const refund = booking.gymClass.startsAt.getTime() - Date.now() >= 2 * HOUR;
    const refunded = await this.prisma.$transaction(async (tx) => {
      // Two cancels at once: only the one that really deletes gives the credit back.
      const gone = await tx.booking.deleteMany({ where: { id, memberId } });
      if (gone.count === 1 && refund) {
        await tx.member.update({ where: { id: memberId }, data: { credits: { increment: 1 } } });
        return true;
      }
      return false;
    });
    return { refund: refunded };
  }
}
