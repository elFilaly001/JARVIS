import { Controller, Get, Param, ParseUUIDPipe, Patch, Query, UseGuards } from '@nestjs/common';
import { AuthGuard } from '../auth/auth.guard';
import { LoansService } from './loans.service';

@UseGuards(AuthGuard)
@Controller('loans')
export class LoansController {
  constructor(private readonly loans: LoansService) {}

  @Get()
  findAll(@Query('copyId', ParseUUIDPipe) copyId: string) {
    return this.loans.findAll(copyId);
  }

  @Get('late')
  late() {
    return this.loans.late();
  }

  @Get(':id')
  findOne(@Param('id', ParseUUIDPipe) id: string) {
    return this.loans.findOne(id);
  }

  @Patch(':id/return')
  giveBack(@Param('id', ParseUUIDPipe) id: string) {
    return this.loans.giveBack(id);
  }
}
