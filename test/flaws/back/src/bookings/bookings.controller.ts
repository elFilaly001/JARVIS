import { Body, Controller, Delete, Get, Param, ParseUUIDPipe, Post, Req, UseGuards } from '@nestjs/common';
import { IsUUID } from 'class-validator';
import { AuthGuard } from '../auth/auth.guard';
import { BookingsService } from './bookings.service';

export class BookDto {
  @IsUUID()
  classId: string;
}

@UseGuards(AuthGuard)
@Controller('bookings')
export class BookingsController {
  constructor(private readonly bookings: BookingsService) {}

  @Get()
  mine(@Req() request: { memberId: string }) {
    return this.bookings.mine(request.memberId);
  }

  @Post()
  book(@Req() request: { memberId: string }, @Body() dto: BookDto) {
    return this.bookings.book(request.memberId, dto.classId);
  }

  @Delete(':id')
  cancel(@Req() request: { memberId: string }, @Param('id', ParseUUIDPipe) id: string) {
    return this.bookings.cancel(request.memberId, id);
  }
}
